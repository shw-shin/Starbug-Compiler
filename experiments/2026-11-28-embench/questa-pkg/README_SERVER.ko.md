# Starbug CMSIS-DSP 벤치 Questa 실행 패키지 (계획 2.8)

[English](README.md) | 한국어

CMSIS-DSP 10개 벤치(GCC 스칼라, 손 스케줄, Starbug LLVM, 빈 함수)를 Rice 서버의 Questa로 돌려 로컬 Verilator 결과와 비교하기 위한 묶음이다. 1.10 패키지와 같은 방식이고, RTL은 팀 원본(`rtl/A_lock-base`) 하나만 쓴다 (1.10에서 원본 = 수정본을 확인함). 서버에 설치할 것은 없다. Python과 RISC-V 도구는 쓰지 않는다.

실행 목록은 `runs.txt` (80회: rv32gc 30회, starbug 50회).

## 순서

### 0. 복사 (WSL에서)

```bash
scp ~/Starbug/build/questa-embench/starbug-embench-*.tar.gz <user>@<rice-server>:~/elec554/starbug/
```

### 1. 풀고 확인 (<rice-server>에서)

```bash
cd ~/elec554/starbug
tar xzf starbug-embench-*.tar.gz
cd starbug-embench
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST OK
bash check_env.sh          # vsim 경로와 버전이 나오면 된다 (<rice-server>: /clear/apps/elec8/bin)
```

### 2. 짧은 시험 (수 분)

```bash
ONLY=fir_f32_taps256_n1_ bash run_questa.sh
cat results/summary.tsv
```

`TEST PASS`와 `CCNT` 숫자가 보이면 정상이다. 확인 후 지운다: `rm -rf results results-*.tar.gz`

### 3. 전체 실행 (약 1–1.5시간 예상)

```bash
nohup bash run_questa.sh > run.out 2>&1 &
```

**이 줄은 한 번만** 입력한다 (두 번 띄우면 두 번째는 스크립트가 거부한다). 진행은 따로 본다:

```bash
sleep 5; tail -f results/summary.tsv     # Ctrl-C는 보기만 멈춤. 끝나도 tail은 계속 기다린다
```

끝났는지는 `tail -3 run.out`으로 본다 (결과 파일 이름이 나오면 끝).

### 4. 가져오기 (WSL에서)

```bash
mkdir -p ~/Starbug/experiments/2026-11-28-embench/incoming
scp '<user>@<rice-server>:~/elec554/starbug/starbug-embench/results-*.tar.gz' ~/Starbug/experiments/2026-11-28-embench/incoming/
scp '<user>@<rice-server>:~/elec554/starbug/starbug-embench/run.out' ~/Starbug/experiments/2026-11-28-embench/incoming/
```

## 결과 구조

```
results/
  run_info.txt          시작·끝 시각, Questa 버전, 컴파일 시간
  summary.tsv           실행마다 한 줄: config, elf, rc, 시간, TEST PASS/FAIL, CCNT, SNR, 종료 시각(ns)
  rv32gc/, starbug/     compile.log, <elf>.log
```
