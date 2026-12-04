from datetime import datetime,timezone
from fastapi import FastAPI
from fastapi.testclient import TestClient
from monitoring.application.use_cases import MonitoringUseCases
from monitoring.domain.policy import StatusPolicy
from monitoring.presentation.api import router
from tests.conftest import FakeAudit,FakeHealth

def test_services_endpoint(repository):
    app=FastAPI();app.state.use_cases=MonitoringUseCases(repository,FakeHealth(),FakeAudit(),StatusPolicy(1000,2,15));app.include_router(router)
    with TestClient(app) as client:
        response=client.get('/services')
        assert response.status_code==200
        assert response.json()['services'][0]['service_name']=='message'
