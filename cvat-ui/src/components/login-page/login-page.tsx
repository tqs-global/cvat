// Copyright (C) 2020-2022 Intel Corporation
// Copyright (C) CVAT.ai Corporation
//
// SPDX-License-Identifier: MIT

import React from 'react';
import { RouteComponentProps, useHistory } from 'react-router';
import { withRouter } from 'react-router-dom';
import { Row, Col } from 'antd/lib/grid';
import Button from 'antd/lib/button';

import SigningLayout, { formSizes } from 'components/signing-common/signing-layout';
import LoginForm, { LoginData } from './login-form';

interface LoginPageComponentProps {
    fetching: boolean;
    renderResetPassword: boolean;
    renderRegistrationComponent: boolean;
    renderBasicLoginComponent: boolean;
    hasEmailVerificationBeenSent: boolean;
    onLogin: (credential: string, password: string) => void;
}

function LoginPageComponent(props: LoginPageComponentProps & RouteComponentProps): JSX.Element {
    const history = useHistory();
    const {
        fetching, renderResetPassword, renderRegistrationComponent, renderBasicLoginComponent,
        hasEmailVerificationBeenSent, onLogin,
    } = props;

    if (hasEmailVerificationBeenSent) {
        history.push('/auth/email-verification-sent');
    }
    return (
        <SigningLayout>
            <Col {...formSizes.wrapper}>
                <Row justify='center'>
                    <Col {...formSizes.form}>
                        <div style={{ padding: '0 20px', width: '100%', textAlign: 'center' }}>
                            <h2 style={{ marginBottom: '30px' }}>Sign in</h2>
                            <Button
                                type="primary"
                                size="large"
                                href="/api/auth/oidc/keycloak/login/"
                                style={{
                                    width: '100%',
                                    height: '50px',
                                    fontSize: '16px',
                                    backgroundColor: '#0066CC'
                                }}
                            >
                                Login
                            </Button>
                            <div style={{ marginTop: '20px', display: 'none' }}>
                                {/* Standard login form hidden */}
                                <LoginForm
                                    fetching={fetching}
                                    renderResetPassword={renderResetPassword}
                                    renderRegistrationComponent={renderRegistrationComponent}
                                    renderBasicLoginComponent={renderBasicLoginComponent}
                                    onSubmit={(loginData: LoginData): void => {
                                        onLogin(loginData.credential, loginData.password);
                                    }}
                                />
                            </div>
                        </div>
                    </Col>
                </Row>
            </Col>
        </SigningLayout>
    );
}

export default withRouter(LoginPageComponent);
