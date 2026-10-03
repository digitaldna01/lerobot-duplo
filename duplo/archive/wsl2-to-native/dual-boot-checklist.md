# Ubuntu 듀얼 부팅 사전 점검 (2026-09-20 작성)

이 PC(MSI PRO Z690-A WIFI DDR4, Windows 11 Home)에 Ubuntu 24.04 LTS를 듀얼 부팅으로 설치하기 전에 확인·결정할 것. 위에서부터 순서대로. **A는 이미 확인됨, B는 사용자가 확인·결정, C는 설치 당일.**

## A. 이미 확인된 것 (WSL에서 Windows PowerShell로 조회)

| 항목                     | 값                                         | 판정                                           |
| ------------------------ | ------------------------------------------ | ---------------------------------------------- |
| 펌웨어                   | UEFI                                       | ✅ 정상 듀얼부팅 가능                          |
| Secure Boot              | **꺼짐**                                   | ✅ NVIDIA 드라이버 서명 문제 없음              |
| 저장장치 컨트롤러        | Standard NVM Express (Intel RST/VMD 아님)  | ✅ Ubuntu 설치기가 디스크를 바로 봄            |
| 네트워크                 | Intel I225-V 유선 이더넷 (연결 중)         | ✅ 24.04 커널 기본 지원                        |
| GPU                      | RTX 3080                                   | ✅ 설치 시 "third-party drivers" 체크하면 자동 |
| 메인보드                 | MSI Z690 → 부팅 메뉴 **F11**, BIOS **Del** |                                                |
| 빠른 시작 (Fast Startup) | **켜짐**                                   | ⚠️ B4에서 끌 것                                |
| BitLocker                | 조회 불가(관리자 필요)                     | ⚠️ B3에서 확인                                 |

### 디스크 (이게 핵심)

| 디스크 | 모델                   | 종류              | 용량   | 현재 용도      | 여유   |
| ------ | ---------------------- | ----------------- | ------ | -------------- | ------ |
| 1      | SK hynix SHPP41-1000GM | NVMe              | 932 GB | **C: Windows** | 114 GB |
| 2      | Samsung MZVPW256HEGL   | NVMe              | 238 GB | E: "DATA 02"   | 69 GB  |
| 0      | Micron MTFDDAK256MAM   | SATA SSD, **MBR** | 238 GB | D: "DATA 01"   | 42 GB  |

C:는 여유가 114 GB뿐이라 **축소해서 Ubuntu를 넣기엔 부족**하다(Ubuntu 100–200 GB 필요, Windows에도 여유를 남겨야 함). 대신 디스크가 3개라 **256 GB 디스크 하나를 통째로 Ubuntu에 주는 것**이 가장 안전하고 간단하다 — 파티션 축소 없음, Windows 디스크는 손대지 않음, 되돌리기도 그 디스크만 포맷하면 끝.

## B. 사용자가 확인·결정할 것 (순서대로)

### B1. 어느 디스크를 Ubuntu에 줄지 결정 ← 가장 먼저

후보는 둘. 어느 쪽이든 그 디스크의 **데이터를 다른 곳으로 옮겨야** 한다.

| 후보                                   | 장점                                         | 옮길 데이터    |
| -------------------------------------- | -------------------------------------------- | -------------- |
| **디스크 2 (Samsung NVMe, E:)** — 권장 | NVMe라 빠름. GPT라 그대로 씀                 | E:의 약 169 GB |
| 디스크 0 (Micron SATA, D:)             | 느림(SATA). MBR이라 설치기가 GPT로 다시 잡음 | D:의 약 196 GB |

확인할 것:

- [ ] D:와 E:에 뭐가 들어 있는지 (파일 탐색기 → 우클릭 → 속성, 또는 큰 폴더 위주로)
- [ ] 그 데이터를 어디로 옮길지: C:(114 GB 여유 — 부족할 수 있음), 다른 디스크, 외장 드라이브, 클라우드, 또는 지워도 되는지
- [ ] 결정: **Ubuntu 디스크 = \_\_\_**

Ubuntu 쪽 용량 계획(238 GB 기준): 시스템 30 GB + uv 환경·torch 10 GB + 데이터셋(카메라 2대 640×480@30, 에피소드당 ~20 MB → 1,000 에피소드 20 GB) + 학습 체크포인트(정책당 수 GB) → 충분.

### B2. 백업

- [ ] C:에서 잃으면 안 되는 것(문서, 사진, 프로젝트) 외장 드라이브나 클라우드에 복사. 디스크를 통째로 쓰는 방식이라 Windows 디스크를 건드리진 않지만, 설치기에서 디스크를 잘못 고르는 실수에 대한 보험.
- [ ] 이 레포는 `origin/main`에 푸시돼 있음 (`4c202e0`). WSL 안의 다른 작업물이 있으면 확인.

### B3. BitLocker / 장치 암호화 확인

Windows 11 Home은 "장치 암호화"가 켜져 있을 수 있다. 켜져 있으면 Ubuntu에서 Windows 파티션을 못 읽고, 부팅 구성이 바뀌면 복구 키를 요구한다.

- [ ] 설정 → 개인 정보 및 보안 → **장치 암호화** → 켜져 있으면 **끄기** (또는 관리자 PowerShell에서 `manage-bde -status C:`로 확인)
- [ ] 켜져 있었다면 복구 키를 Microsoft 계정에서 확인해 적어 둘 것 (account.microsoft.com/devices/recoverykey)

### B4. 빠른 시작 끄기

켜져 있으면 Windows가 디스크를 잠근 채 종료해서 Ubuntu에서 NTFS를 못 읽고, 드물게 부트 항목이 꼬인다.

- [ ] 제어판 → 전원 옵션 → "전원 단추 작동 설정" → "현재 사용할 수 없는 설정 변경" → **빠른 시작 켜기 체크 해제** → 저장

### B5. Windows 업데이트 마무리

- [ ] 설정 → Windows Update → 대기 중인 업데이트 설치·재부팅 완료. 설치 도중 Windows가 부트 항목을 다시 쓰는 일을 피하기 위함.

### B6. 준비물

- [ ] USB 메모리 8 GB 이상 (내용 지워짐)
- [ ] Ubuntu 24.04 LTS Desktop ISO — https://ubuntu.com/download/desktop
- [ ] Rufus — https://rufus.ie (설정: 파티션 방식 **GPT**, 대상 시스템 **UEFI**, 그 외 기본)
- [ ] 유선 랜 연결 유지 (설치 중 드라이버·업데이트 다운로드)
- [ ] 로봇 USB(팔 4개, 카메라)는 설치 중엔 뽑아 둘 것 — 설치기가 혼동할 이유는 없지만 불필요한 변수 제거

### B7. BIOS 확인 (선택, 당일 해도 됨)

- [ ] 부팅 시 Del → Boot 항목에서 CSM(레거시) **꺼짐**, UEFI 모드 확인 (지금 Windows가 UEFI로 부팅 중이므로 거의 확실)
- [ ] SATA/NVMe 모드가 AHCI/표준 (A에서 확인됨)

## C. 설치 당일 순서 (참고)

1. B1에서 정한 디스크의 데이터 이동 완료 확인 → 그 드라이브가 비어 있는지 다시 확인
2. Rufus로 USB 제작 → USB 꽂고 재부팅 → **F11** → "UEFI: <USB 이름>" 선택
3. Ubuntu 설치기: 언어·키보드 → 네트워크 연결 → "Interactive installation" → "Extended selection" → **third-party software / graphics drivers 체크**
4. 설치 유형에서 **"Manual installation"** 또는 "Erase disk and install" 이 뜨면 → **반드시 대상 디스크가 B1에서 정한 256 GB 디스크(Samsung 또는 Micron)인지 모델명으로 확인.** 1 TB SK hynix가 아닌지 두 번 본다. 이 화면이 유일하게 위험한 단계.
5. 사용자 이름·비밀번호 → 설치 → 재부팅 → GRUB에 Ubuntu / Windows Boot Manager 둘 다 보이면 성공
6. Ubuntu 첫 부팅: `nvidia-smi` 확인 → `timedatectl set-local-rtc 1` (Windows와 시계 어긋남 방지) → `sudo apt install git curl` → `git clone https://github.com/digitaldna01/lerobot-duplo.git` → [../DESKTOP-SETUP.md](../DESKTOP-SETUP.md) §2부터. **소요 시간과 막힌 곳을 기록** (Stage 0 리부트 테스트)

## 되돌리기

Ubuntu가 필요 없어지면: Windows에서 디스크 관리로 그 디스크를 포맷 → 관리자 cmd에서 `bcdedit /enum firmware`로 Ubuntu 부트 항목 확인 후 `bcdedit /delete {id}`. Windows 디스크는 처음부터 손대지 않았으므로 그걸로 끝.
