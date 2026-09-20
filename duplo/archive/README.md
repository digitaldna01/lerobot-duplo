# archive

맥에서 lerobot 0.4.0으로 작업하던 시절의 산출물. **현재 설정에 불러다 쓰지 말 것.**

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
