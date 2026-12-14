# 직접 수집한 Starbug 문서

[English](README.md) | 한국어

GitHub 저장소에는 없지만 배경 자료로 쓴 공개 STARBUG 문서. PDF는 여기서 재배포하지 않으며, 거기서 가져온 주장의 출처를 추적할 수 있도록 목록만 둔다. 팀 보고서 저장소(`docs/starbug-fp-docs/`, `scripts/clone_all.sh`가 만듦)는 `repos.lock`에 고정되어 있다.

| 문서 (원래 파일) | 내용 | 원래 파일 이름 · 비고 |
| --- | --- | --- |
| `RISCV-Summit-EU-2026_pretalx.pdf` | RISC-V Summit Europe 2026 포스터 발표 "STARBUG: RISC-V Hint Instructions for Lightweight VLIW Execution on Embedded DSP Workloads"의 pretalx 페이지 (2026-06-11, Poster Island C, Leo Marek). 초록: HINT로 정적 번들 표시, MPACT 프로토타입, CVW 기반 4-wide 정수 VLIW, Questa/Verilator 검증, FPGA, FFT/FIR/IIR/내적 커널. 2쪽 | `STARBUG_ RISC-V Hint Instructions for Lightweight VLIW Execution on Embedded DSP Workloads __ RISC-V Summit Europe 2026 __ pretalx.pdf` |
| `Starbug_RISC-V_Europ_ND00HNc.pdf` | 위 발표의 포스터 ("STARBUG - Hybrid VLIW", pretalx 페이지에 "Poster"로 링크됨). 기존 VLIW의 문제, `c.li x0, N` 번들 표시, 실행 모델. 1쪽 | 이름 그대로 |
| `STARBUG_Abstract_CASS.pdf` | 2쪽 확장 초록 "Exploiting RISC-V Hint Instructions for Lightweight VLIW Execution" (Marek, Chekler, Chen, Chae, Carr, Simar, 2026-01). MPACT 평가, CVW RTL, 손으로 쓴 DSP 벤치마크 (FFT, IIR, FIR, 내적) | 제1저자 웹사이트에도 있음 |

내용 설명은 PDF 본문으로 확인했다 (2026-11-25).
