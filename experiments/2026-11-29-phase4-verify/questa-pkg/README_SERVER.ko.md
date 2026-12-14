# Starbug 4단계 최종 빌드: Questa 실행 패키지 (계획 4.3)

[English](README.md) | 한국어

4단계 최종 ELF(후보 3, 2, 6을 켠 컴파일러)를 Rice 서버의 Questa로 돌려 로컬 Verilator 결과와 비교하기 위한 묶음이다. 패키지 구성과 스크립트는 2.8 패키지와 같다. 팀 원본 RTL(`rtl/A_lock-base`)만 쓴다. 서버에는 아무것도 설치하지 않고, Python이나 RISC-V 도구도 쓰지 않는다.

실행 목록은 `runs.txt`다. 24회이고, 모두 `starbug` 설정이다.
- CMSIS-DSP 벤치 10개
- 팀 정수 커널 13개(결과는 `STARBUG_BENCH ... checksum=` 줄)
- 겹침 시험 `alias_test_starbug`(`TEST PASS` 출력)

## 순서

### 0. 복사 (WSL에서)

```bash
scp ~/Starbug/build/questa-phase4/starbug-phase4-*.tar.gz <user>@<rice-server>:~/elec554/starbug/
```

### 1. 풀고 확인 (<rice-server>에서)

```bash
cd ~/elec554/starbug
tar xzf starbug-phase4-*.tar.gz
cd starbug-phase4
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST OK
bash check_env.sh          # vsim 경로와 버전이 나와야 함 (<rice-server>: /clear/apps/elec8/bin)
```

### 2. 짧은 시험 (몇 분)

```bash
ONLY=fir_f32_taps256_n1_ bash run_questa.sh
cat results/summary.tsv
```

`TEST PASS`와 `CCNT` 숫자가 나오면 된다. 그다음 지운다: `rm -rf results results-*.tar.gz`

### 3. 전체 실행 (약 30분, 추정)

```bash
nohup bash run_questa.sh > run.out 2>&1 &
```

**이 줄은 한 번만** 입력한다(두 번째 실행은 스크립트가 거부한다). 진행은 따로 본다.

```bash
sleep 5; tail -f results/summary.tsv     # Ctrl-C는 보기만 멈춤
```

끝났는지 보려면: `tail -3 run.out` (끝나면 결과 파일 이름이 나온다).

### 4. 가져오기 (WSL에서)

```bash
mkdir -p ~/Starbug/experiments/2026-11-29-phase4-verify/incoming
scp '<user>@<rice-server>:~/elec554/starbug/starbug-phase4/results-*.tar.gz' ~/Starbug/experiments/2026-11-29-phase4-verify/incoming/
scp '<user>@<rice-server>:~/elec554/starbug/starbug-phase4/run.out' ~/Starbug/experiments/2026-11-29-phase4-verify/incoming/
```

## 결과 구성

```
results/
  run_info.txt          시작/끝 시각, Questa 버전, 컴파일 시간
  summary.tsv           실행마다 한 줄: config, elf, rc, 시간, TEST PASS/FAIL, CCNT, SNR, 종료 시각 (ns)
  starbug/              compile.log, <elf>.log
```
