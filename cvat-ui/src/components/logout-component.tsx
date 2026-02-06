// Copyright (C) CVAT.ai Corporation
//
// SPDX-License-Identifier: MIT

import Spin from 'antd/lib/spin';
import React, { useEffect } from 'react';
import { useDispatch } from 'react-redux';
import { useHistory } from 'react-router';

import { saveLogsAsync } from 'actions/annotation-actions';
import { logoutAsync } from 'actions/auth-actions';

function LogoutComponent(): JSX.Element {
    const dispatch = useDispatch();
    const history = useHistory();

    useEffect(() => {
        dispatch(saveLogsAsync()).then(() => {
            dispatch(logoutAsync()).then(() => {
                // Redirect to Keycloak Logout endpoint
                // Build URLs dynamically from current hostname for production compatibility
                const keycloakBaseUrl = window.location.hostname.includes('localhost')
                    ? 'http://localhost:8180'
                    : `https://auth.${window.location.hostname.replace('cvat.', '')}`;
                const redirectUri = encodeURIComponent(window.location.origin);
                const logoutUrl = `${keycloakBaseUrl}/realms/india-datasets/protocol/openid-connect/logout?client_id=cvat-client&post_logout_redirect_uri=${redirectUri}`;
                window.location.href = logoutUrl;
            });
        });
    }, []);

    return (
        <div className='cvat-logout-page cvat-spinner-container'>
            <Spin className='cvat-spinner' />
        </div>
    );
}

export default React.memo(LogoutComponent);
