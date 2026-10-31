# duplo/rollout_stage2_dagger1_50k 배치표

체크포인트 `act_stage2_pick_dagger1_50k` (last, `stage2_pick` 95 + DAgger 교정 39), temporal ensembling, 에피소드 45 s. 1 회차 `rollout_stage2_50k` (2/32) 와 같은 배치·순서 (seed 2, 32 개 일치 확인). 비교 대상: 성공 수, 실패 코드, 놓기 장면에서 그리퍼를 여는지 (누르기 교정이 놓기를 막는지, 오프라인 21/32 vs 이전 19/32).

- 만든 날: 2026-10-31, seed 2
- 학습 중심 (8): c3 c5 d4 e3 g3 h3 c4 f3
- 평가용 (학습에서 뺌): 없음
- 방향: 0 45 90 135 deg, 반복 1 → 32 에피소드
- 목표(파랑): center

좌표: 판의 top 화면 왼쪽 위 1/4 (8×8 스터드), 행 a~h = 로봇 쪽부터, 열 1~8 = 화면 왼쪽부터. 파랑 2×4 는 판 정중앙(판 8~9 열, 7~10 줄)이라 이 영역에서는 g8·h8. 노랑도 2×4. pickup_cell = 노랑 중심을 올릴 스터드. 그림: `episodes_meta.py show <스터드> <방향>`. 방향 0 = 긴 축이 로봇 쪽을 향함(파랑과 같은 방향), 시계 방향(위에서 볼 때)으로 증가.
`episode` 가 빈 줄은 아직 녹화하지 않은 배치. 도구: `duplo/tools/episodes_meta.py`.
