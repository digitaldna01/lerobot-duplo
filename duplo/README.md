# DUPLO Robot

SO-101 + LeRobot로 DUPLO 구조물을 조립하는 프로젝트. 게이트 기반 로드맵으로 "한 브릭 자율 삽입"에서 "설명서를 읽고 조립"까지 단계적으로 올라간다.

**지배 문서: [docs/Duplo_Robot_Project_Plan_v1.2.pdf](docs/Duplo_Robot_Project_Plan_v1.2.pdf)** (31p). 이 README와 충돌하면 그 PDF가 이긴다.

**데스크톱에서 처음 받았다면 [DESKTOP-SETUP.md](DESKTOP-SETUP.md)부터 본다.**

## 이 레포의 구성

레포 루트는 **lerobot v0.4.0 소스 그대로**이고, 우리 것은 전부 `duplo/` 아래에 있다. `duplo-baseline` 브랜치에는 아래 두 개의 소스 패치가 커밋되어 있다.

| 패치 | 파일 | 내용 |
|---|---|---|
| 종료 시 토크 해제 | `src/lerobot/motors/motors_bus.py` | 모터 하나가 에러를 내도 나머지와 다른 팔까지 토크를 끝까지 해제. 회귀 테스트는 `tests/motors/test_feetech.py` |
| 팔로워 P 게인 | `src/lerobot/robots/so100_follower/so100_follower.py` | `P_Coefficient` 16 → 24. 추종 RMS 오차 절반, 지연 100→60 ms, 정지 떨림 증가 없음 |

`duplo/notes/local-patches-record.patch`는 같은 내용의 패치 파일이다. 이미 커밋되어 있으니 다시 적용할 필요는 없고, 나중에 다른 버전으로 옮길 때 참고용이다.

## 현재 위치

**Stage 0** — 재현 가능한 베이스라인 고정. 데스크톱 이전 중.

## 베이스라인 팔 선택

계획서 C4에 따라 한 쌍만 쓴다. 결함 이력이 없는 개체로 조합했다. 근거는 [notes/hardware-notes.md](notes/hardware-notes.md).

| 역할 | 선택 | 비고 |
|---|---|---|
| 리더 | 오른쪽 리더 (`my_bi_leader_right`) | 결함 이력 없음 |
| 팔로워 | 왼쪽 팔로워 (`my_bi_follower_left`) | 결함 이력 없음 |
| 보류 | 왼쪽 리더 | 전원 순단 이력. DC 잭과 케이블 점검 필요 |
| 보류 | 오른쪽 팔로워 | wrist_roll 폭주 이력. 전원 재투입으로 회복, 전 범위 스윕 통과 |

## 폴더

| 경로 | 내용 |
|---|---|
| `docs/` | 계획서 v1.2와 v1.1, 최초 타당성 검토, v1.2 부록의 편집 가능한 원본 HTML |
| `tools/` | 하드웨어 보조 스크립트 4개 (아래) |
| `notes/` | 하드웨어 이력, 패치 기록, 맥 venv 패키지 목록 |
| `calibration/` | 캘리브레이션 JSON 4개. `~/.cache/huggingface/lerobot/calibration/` 로 복사해 쓴다 |

### tools/

포트 경로가 맥 기준으로 하드코딩되어 있다. 리눅스에서는 [DESKTOP-SETUP.md](DESKTOP-SETUP.md) 5번의 표대로 고친다.

| 파일 | 하는 일 |
|---|---|
| `identify_arms.py` | 각 포트의 모터 EEPROM을 캘리브레이션 파일과 대조해 어느 팔인지 식별하고 텔레옵 명령을 출력 |
| `motor_hold_step_test.py` | 모터 한 개의 위치 제어가 정상인지 안전하게 확인. 폭주 시 0.1초 내 토크 차단 |
| `release_arms.py` | 에러 플래그와 무관하게 팔로워 토크를 해제하고 과부하 플래그를 지움. 텔레옵이 traceback으로 죽은 뒤 실행 |
| `teleop_log.py` | 한 쌍만 텔레옵하며 관절별 명령/위치/전류를 기록하고 추종 오차와 실패 통계를 출력 |

## 운영 규칙

- 텔레옵 종료는 항상 **Ctrl+C**. Ctrl+Z는 프로세스가 시리얼 포트를 쥔 채 멈춰서 다음 실행을 막는다. 막혔으면 `pgrep -fl lerobot-`로 확인한다.
- 리더 그리퍼를 2초 넘게 꽉 쥐지 않는다. 팔로워 그리퍼 과부하 보호가 걸리고, 그 뒤 그 모터의 모든 응답 패킷에 에러 플래그가 붙는다. 걸렸으면 `python duplo/tools/release_arms.py`.
- 수집 세션에서는 50에피소드마다 5분 쉬고 서보 온도를 확인한다 (계획서 C16).
- 하드웨어를 사기 전에 병목 이름, 기준 지표, 개선 기대 메커니즘, 평가 설계, 최대 지출을 먼저 적는다 (계획서 §11).
- 게이트 100회 시행은 조작자가 **녹화되는 카메라 화면만** 보고 수행한다 (계획서 C10).

## 다음 할 일 (Stage 0)

1. 데스크톱 환경 구축과 버전 고정 → [DESKTOP-SETUP.md](DESKTOP-SETUP.md)
2. udev 규칙으로 시리얼/카메라 경로 고정 (C15)
3. 알려진 결함 3종 정리 (C1/C2). 보류 쌍을 쓰지 않는 것이 두 건의 문서화된 우회에 해당한다
4. 베이스라인 쌍 텔레옵 확인
5. 리부트 테스트: 체크리스트만 보고 15분 안에 텔레옵 + 카메라 녹화

병행: 손목 카메라(OV9782)와 마운트 주문. 계획서 C9에서 Stage 1로 당겼다.
