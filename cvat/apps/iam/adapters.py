# Copyright (C) CVAT.ai Corporation
# Copyright (C) India Datasets Platform
#
# SPDX-License-Identifier: MIT

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseRedirect

import logging

logger = logging.getLogger(__name__)


class DefaultAccountAdapterEx(DefaultAccountAdapter):
    """Extended account adapter for CVAT with custom redirects"""
    
    def respond_email_verification_sent(self, request, user):
        return HttpResponseRedirect(settings.ACCOUNT_EMAIL_VERIFICATION_SENT_REDIRECT_URL)

    def get_logout_redirect_url(self, request):
        """Redirect to Keycloak logout page after CVAT logout"""
        # Get OIDC provider config (assuming single provider)
        oidc_provider = settings.SOCIALACCOUNT_PROVIDERS.get('openid_connect', {}).get('APPS', [{}])[0]
        server_url = oidc_provider.get('settings', {}).get('server_url', '')
        
        # Construct Keycloak logout URL
        # We need to replace the internal container ID with the external hostname if possible,
        # or rely on KEYCLOAK_URL env var if available.
        # Here we assume standard browser-accessible URL structure.
        
        # If server_url is internal (http://keycloak:8180), we need to change it to browser-accessible (http://localhost:8180)
        # But robust way is to use a setting.
        # For now, let's look for a CVAT_OIDC_LOGOUT_URL or construct it.
        
        # Fallback to hardcoded for this environment if strict, or dynamic
        # Since we set KC_HOSTNAME_URL=http://localhost:8180, we should use that.
        
        # Better: use a dedicated setting
        keycloak_logout_url = "http://localhost:8180/realms/india-datasets/protocol/openid-connect/logout"
        return_to = "http://cvat.localhost"
        
        return f"{keycloak_logout_url}?post_logout_redirect_uri={return_to}"


class KeycloakOIDCAdapter(DefaultSocialAccountAdapter):
    """
    Custom adapter for Keycloak OIDC that enforces role-based access control.
    
    Users must have at least one of the required roles (annotator, annotation_reviewer,
    data_scientist, platform_admin) to access CVAT. Users without these roles
    (e.g., field_worker) will be denied access with a clear message.
    
    This enables the India Datasets Platform to have different user roles:
    - field_worker: Can only access ODK Central
    - annotator: Can access both ODK Central and CVAT
    """
    
    def is_auto_signup_allowed(self, request, sociallogin):
        """
        Force auto-signup to be allowed for Keycloak users.
        This prevents the intermediate signup form from showing up.
        """
        return True

    def pre_social_login(self, request, sociallogin):
        """
        Called after successful OIDC authentication but before the user is logged in.
        Check if user has required roles for CVAT access.
        """
        super().pre_social_login(request, sociallogin)
        
        # Get required roles from settings
        required_roles = getattr(settings, 'CVAT_REQUIRED_ROLES', [])
        if not required_roles:
            logger.debug("No CVAT_REQUIRED_ROLES configured, allowing all users")
            return  # No role restriction
        
        # Extract user roles from token
        extra_data = sociallogin.account.extra_data
        user_roles = self._extract_roles(extra_data)
        
        logger.info(f"User attempting CVAT login with roles: {user_roles}")
        logger.debug(f"Required roles for access: {required_roles}")
        
        # Check if user has at least one required role
        has_access = any(role.strip() in required_roles for role in user_roles)
        
        if not has_access:
            email = extra_data.get('email', 'unknown')
            logger.warning(f"Access denied for user {email}. User roles: {user_roles}, Required: {required_roles}")
            raise PermissionDenied(
                "Access denied. You do not have permission to access CVAT. "
                "Only users with annotator, annotation_reviewer, data_scientist, or platform_admin roles can access this platform. "
                "Please contact your administrator if you believe you should have access."
            )
        
        logger.info(f"Access granted for user with roles: {user_roles}")
    
    def _extract_roles(self, extra_data):
        """
        Extract realm roles from Keycloak token data.
        
        Keycloak can include roles in different claims depending on configuration:
        - realm_access.roles: Standard Keycloak realm roles
        - roles: Direct roles claim (if using custom mapper)
        - groups: Group membership (alternative approach)
        
        Args:
            extra_data: Dictionary of claims from the OIDC token
            
        Returns:
            List of role names the user has
        """
        roles = []
        
        # Try realm_access.roles (standard Keycloak format)
        realm_access = extra_data.get('realm_access', {})
        if isinstance(realm_access, dict):
            realm_roles = realm_access.get('roles', [])
            if isinstance(realm_roles, list):
                roles.extend(realm_roles)
        
        # Try direct roles claim (if using custom mapper)
        if 'roles' in extra_data:
            direct_roles = extra_data['roles']
            if isinstance(direct_roles, list):
                roles.extend(direct_roles)
            elif isinstance(direct_roles, str):
                roles.append(direct_roles)
        
        # Try groups claim (alternative approach)
        groups = extra_data.get('groups', [])
        if isinstance(groups, list):
            roles.extend(groups)
            
        # Try resource_access (client roles)
        resource_access = extra_data.get('resource_access', {})
        if isinstance(resource_access, dict):
            for client_id, client_data in resource_access.items():
                if isinstance(client_data, dict):
                    client_roles = client_data.get('roles', [])
                    if isinstance(client_roles, list):
                        roles.extend(client_roles)
        
        # Deduplicate and clean
        roles = list(set(role.strip() for role in roles if role))
        
        logger.debug(f"Extracted roles from token: {roles}")
        return roles
    
    # Keycloak role → CVAT Django group mapping (highest-privilege first)
    ROLE_GROUP_MAP = [
        ("platform_admin", "admin"),
        ("data_scientist", "user"),
        ("annotation_reviewer", "user"),
        ("annotator", "worker"),
    ]

    def save_user(self, request, sociallogin, form=None):
        """
        Save user after successful OIDC login.
        Map Keycloak claims to CVAT user fields and assign Django groups.
        """
        from django.contrib.auth.models import Group

        user = super().save_user(request, sociallogin, form)
        
        extra_data = sociallogin.account.extra_data
        
        # Update user fields from Keycloak claims
        updated = False
        
        if 'given_name' in extra_data and extra_data['given_name']:
            user.first_name = extra_data['given_name']
            updated = True
            
        if 'family_name' in extra_data and extra_data['family_name']:
            user.last_name = extra_data['family_name']
            updated = True
            
        if 'email' in extra_data and extra_data['email']:
            user.email = extra_data['email']
            updated = True
        
        if 'preferred_username' in extra_data and extra_data['preferred_username']:
            # Only update username if it's a system-generated one
            if user.username.startswith('user_'):
                user.username = extra_data['preferred_username']
                updated = True
        
        # --- Keycloak role → CVAT group mapping ---
        user_roles = self._extract_roles(extra_data)
        target_group_name = None

        for kc_role, cvat_group in self.ROLE_GROUP_MAP:
            if kc_role in user_roles:
                target_group_name = cvat_group
                break  # first match wins (highest privilege)

        if target_group_name:
            try:
                target_group = Group.objects.get(name=target_group_name)
                # Replace all current groups with the single mapped group
                user.groups.set([target_group])
                # Promote to Django superuser/staff if admin
                if target_group_name == "admin":
                    user.is_superuser = True
                    user.is_staff = True
                else:
                    user.is_superuser = False
                    user.is_staff = False
                updated = True
                logger.info(f"Mapped Keycloak roles {user_roles} → CVAT group '{target_group_name}' for user {user.username}")
            except Group.DoesNotExist:
                logger.warning(f"CVAT group '{target_group_name}' not found, skipping role mapping")

        if updated:
            user.save()
            logger.info(f"Updated CVAT user profile from Keycloak: {user.username}")
            
        return user
    
    def populate_user(self, request, sociallogin, data):
        """
        Populate user data during social login.
        Called when creating a new user or updating existing.
        """
        user = super().populate_user(request, sociallogin, data)
        
        extra_data = sociallogin.account.extra_data
        
        # Set username from Keycloak preferred_username if available
        if 'preferred_username' in extra_data:
            user.username = extra_data['preferred_username']
        
        return user

