from locust import HttpUser, task, between
import random
import uuid
import json
import datetime

class ViashopUser(HttpUser):
    host = "http://localhost:8095"  # 여기에 API의 실제 호스트 주소를 입력하세요 (예: http://localhost:8080)
    wait_time = between(1, 2) # 각 작업 사이에 1초에서 2초 사이로 대기

    # 테스트를 위한 더미 인증 토큰. 실제 환경에서는 유효한 토큰으로 교체해야 합니다.
    # 클라이언트 Passport SN (apiAuth.sn)은 실제 인증 로직에 따라 다르게 설정될 수 있습니다.
    # 여기서는 고정값을 사용하지만, 필요에 따라 로그인 후 토큰을 얻는 Flow를 구현할 수 있습니다.
    auth_token = "Bearer YOUR_JWT_TOKEN_HERE" # 실제 JWT 토큰으로 교체하세요.

    # 락이 externalUserId를 기반으로 걸리므로, 각 사용자마다 고유한 ID를 생성하여 락 경합을 시뮬레이션
    # 이 테스트는 여러 사용자가 동시에 이벤트를 시도하는 상황을 가정합니다.

    @task
    def save_bonus_history_tidy_event(self):
        external_user_id = str(uuid.uuid4()) # 매 요청마다 고유한 사용자 ID 생성
        external_user_phone_number = f"010-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}"
        external_user_email = f"user_{external_user_id.split('-')[0]}@example.com"
        external_user_name = f"TestUser_{external_user_id.split('-')[1]}"


        payload = {
            "bonusType": "TIDY_EVENT",
            "externalUserId": external_user_id,
            "externalUserName": external_user_name,
            "externalUserEmail": external_user_email,
            "externalUserCreatedChannel": "WEB",
            "externalUserPhoneNumber": external_user_phone_number,
            "bonusDate": None # TIDY_EVENT는 bonusDate가 필수가 아님
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": self.auth_token,
            # 'x-client-passport-sn': '1' # 필요에 따라 추가 (ApiAuthUtil.getAuthPrincipal()에서 사용될 수 있음)
        }

        with self.client.post("/api/v1/bonus-history", json=payload, headers=headers, catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            elif response.status_code == 400: # BusinessException 처리
                try:
                    error_data = response.json()
                    if error_data.get("errorType") == "ALREADY_BONUS_RECEIVED":
                        response.success() # 이미 보너스를 받은 경우도 성공으로 간주 (재시도 방지 락 정상 작동)
                        response.name = "/v1/bonus-history [ALREADY_RECEIVED]"
                    elif error_data.get("errorType") == "TIDY_MARKET_EVENT_EXCEEDED_BUDGET":
                        response.success() # 예산 초과도 성공으로 간주 (예산 로직 정상 작동)
                        response.name = "/v1/bonus-history [BUDGET_EXCEEDED]"
                    else:
                        response.failure(f"Unknown 400 error: {error_data}")
                except json.JSONDecodeError:
                    response.failure(f"Failed to decode JSON from 400 response: {response.text}")
            else:
                response.failure(f"Unexpected status code: {response.status_code}, Response: {response.text}")