# archive

지난 환경의 산출물. **현재 설정에 불러다 쓰지 말 것.** 현재 절차는 [../DESKTOP-SETUP.md](../DESKTOP-SETUP.md).

| 폴더                     | 시기                   | 내용                                                  |
| ------------------------ | ---------------------- | ----------------------------------------------------- |
| `mac-0.4.0-calibration/` | 2026-09-12 (맥, 0.4.0) | 0.5.0 이전 규약의 캘리브레이션. 물리 팔 대조용 (아래) |
| `wsl2-to-native/`        | 2026-09-20 ~ 09-27     | WSL2 시절과 네이티브 Ubuntu 전환 기록 (아래)          |

## wsl2-to-native/

2026-09-20 WSL2(Windows 11 + Ubuntu-24.04 배포판)에서 시작했다가, WSL 의 가상 USB 컨트롤러가 카메라 2대 동시 스트리밍을 못 해서(vhci_hcd isochronous 미구현) 2026-09-23 네이티브 Ubuntu 26.04.1 듀얼부팅으로 옮겼다. 전환은 2026-09-27 Stage 0 게이트(12 분)로 끝났다. 링크 안의 `stage0-status.md` 는 지금 `../STATUS.md`, `tools/` 경로는 이 폴더를 가리킨다.

| 파일                         | 내용                                                                                                                  |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `dual-boot-checklist.md`     | 듀얼부팅 사전 점검 (디스크 선택, BitLocker, 빠른 시작, 설치 순서, 되돌리기)                                           |
| `native-ubuntu-checklist.md` | 설치 직전 재점검과 설치 후 확인표. **WSL2 vs 네이티브 실측 비교**(모터 지연 p99 33 → 1.5 ms 등)와 Stage 0 게이트 기록 |
| `desktop-lock-wsl2.txt`      | WSL2 환경 락파일 (2026-09-20). 현재 락은 `../notes/native-lock.txt`                                                   |
| `wsl_attach_arms.sh`         | usbipd 로 CH343 팔을 WSL 에 attach 하던 스크립트. WSL 배포판으로 되돌아갈 때만                                        |

WSL2 에서 겪은 것 중 지금도 의미 있는 결론은 본 문서에 옮겨 두었다: 쓰기 재시도(패치 2), rerun 비차단(패치 4), `--display_data` 와 rerun 뷰어 주의(DESKTOP-SETUP §8).

## mac-0.4.0-calibration/

lerobot 0.5.0에서 캘리브레이션 규약이 바뀌었고 저장 폴더 이름도 `so100_follower` →
`so_follower`로 달라졌다. 이 파일들을 0.6.x에 넣으면 관절이 조용히 잘못 매핑된다.
계획서 C3에 따라 데스크톱에서 새로 잡는다.

남겨둔 이유는 하나다. 각 팔의 homing offset과 범위는 팔마다 고유하므로,
**데스크톱에서 처음 연결했을 때 어느 물리 팔이 어느 포트인지 대조**하는 데 쓸 수 있다.
새로 캘리브레이션하면 모터 EEPROM이 덮어써지므로 그 전에만 유효하다.

| 파일                                                 | 물리 팔                                                                      |
| ---------------------------------------------------- | ---------------------------------------------------------------------------- |
| `robots/so100_follower/my_bi_follower_left.json`     | 왼쪽 팔로워 (5B14031825, 예비)                                               |
| `robots/so100_follower/my_bi_follower_right.json`    | 오른쪽 팔로워 (5B14115175, **베이스라인**. 9/12 wrist_roll 이력은 점검 정상) |
| `teleoperators/so100_leader/my_bi_leader_left.json`  | 왼쪽 리더 (5B14115168, 전원 순단 이력 미확인이라 보류)                       |
| `teleoperators/so100_leader/my_bi_leader_right.json` | 오른쪽 리더 (5B14115209, **베이스라인**)                                     |

베이스라인 쌍은 2026-09-20에 같은 쪽(오른쪽) 쌍으로 확정됐다. 현재 값의 출처는 `tools/armconfig.py`, 이력은 `notes/hardware-notes.md`.
