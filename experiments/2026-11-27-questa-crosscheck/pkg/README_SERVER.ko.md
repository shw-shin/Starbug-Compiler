# Starbug Questa 교차 검증 패키지 (계획 1.10)

[English](README.md) | 한국어

Rice 서버에서 Questa로 Starbug RTL을 돌려, 로컬 Verilator 결과와 비교하기 위한 묶음이다. 서버에 설치할 것은 없다. 필요한 것은 Questa(`vsim`, `vlog`, `vopt`)와 라이선스, `bash`, `make`, `tar`뿐이다. Python과 RISC-V 도구는 쓰지 않는다.

## 무엇을 돌리나

| RTL | 내용 |
| --- | --- |
| A (`rtl/A_lock-base`) | 팀이 공개한 원본 `rvru/cvw@lm/fp` `a3daf96b4` |
| B (`rtl/B_starbug-verilator`) | A + 로컬 Verilator용 수정 (`cache.sv`, `rvvitbwrapper.sv` 두 파일) |

각 RTL에서 `starbug` 설정(ELF 18개 + 번들 디버그 실행 1개)과 `rv32gc` 설정(probe 3개)을 돌린다. 설정마다 한 번만 컴파일하고(`compile.do`, `wally.do`와 같은 옵션) ELF마다 `vsim`을 실행한다.

## 순서

### 0. 패키지를 서버로 복사 (WSL에서)

```bash
scp ~/Starbug/build/questa-xcheck/starbug-xcheck-*.tar.gz <NetID>@<서버>:~/
```

### 1. 풀고 무결성 확인 (서버에서)

```bash
cd ~
tar xzf starbug-xcheck-*.tar.gz
cd starbug-xcheck
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST OK
```

### 2. 환경 확인

```bash
bash check_env.sh
```

- `vsim` 옆에 경로가 나오고 버전이 찍히면 된다. `vlog`, `vopt` 등은 PATH에 없어도 된다 (`vsim` 안에서 쓰는 명령이라 Questa가 자기 설치 폴더에서 찾는다).
- <rice-server>에서는 `/clear/apps/elec8/bin/vsim` (Questa Sim-64 2023.2)이 기본 PATH에 있다 (2026-11-27 확인). 팀 스크립트의 `/rs23/shared/questa/...`는 <rice-server>에 없다.
- `vsim MISSING`이면 출력의 "Candidates"에 나온 디렉터리를 PATH에 넣고 다시 확인한다.
  ```bash
  export PATH=/clear/apps/elec8/bin:$PATH
  bash check_env.sh
  ```
- 라이선스 변수가 모두 `<unset>`이어도 서버 기본 설정으로 될 수 있다. 3단계에서 확인된다.

### 3. 짧은 시험 실행 (수 분)

```bash
VARIANTS=A ONLY=forwarding_probe bash run_questa.sh
```

`results/summary.txt`에 `summary: 0/36 failed`가 보이면 정상이다. 컴파일이 실패하면 `results/A/starbug/compile.log`, 라이선스 문제면 그 로그에 `license`가 보인다. 문제가 있으면 그 로그를 가져온다.

### 4. 전체 실행 (약 1시간 예상, 백그라운드)

```bash
rm -rf results results-*.tar.gz        # 3단계 결과 지우기
nohup bash run_questa.sh > run.out 2>&1 &
```

`nohup` 줄은 **한 번만** 실행한다. 두 번 띄우면 같은 컴파일 라이브러리를 서로 지워 실패한다 (스크립트가 이제 두 번째 실행을 거부한다). 진행은 따로 본다:

```bash
sleep 5; tail -f results/summary.txt   # Ctrl-C로 보기만 멈춤
```

SSH 연결이 끊겨도 `nohup`이라 계속 돈다. 다시 접속해서 `tail results/summary.txt`로 확인한다. 끝나면 `run.out` 마지막에 결과 파일 이름이 나온다.

### 5. 결과를 가져오기 (WSL에서)

```bash
mkdir -p ~/Starbug/experiments/2026-11-27-questa-crosscheck/incoming
scp '<NetID>@<서버>:~/starbug-xcheck/results-*.tar.gz' ~/Starbug/experiments/2026-11-27-questa-crosscheck/incoming/
scp '<NetID>@<서버>:~/starbug-xcheck/run.out' ~/Starbug/experiments/2026-11-27-questa-crosscheck/incoming/
```

그다음 Claude에게 "결과 가져왔다"고 알리면 Verilator 결과와 비교한다.

## 결과 구조

```
results/
  run_info.txt                  시작·끝 시각, Questa 버전
  summary.txt                   실행마다 한 줄: 변형, 설정, ELF, 종료 코드, 시간, 결과 줄
  A/starbug/compile.log         컴파일 로그
  A/starbug/<elf>.log           실행 로그 (프로그램 출력, KWRAP 사이클)
  A/starbug/forwarding_probe_debug.log.gz, ..._debug.D_lines.txt   번들 관측
  A/rv32gc/...  B/...
```

## 참고

- 실행이 끝나면 컴파일된 라이브러리(`rtl/*/sim/questa/wkdir`)는 지운다. 결과에는 필요 없다.
- 디스크는 결과 포함 수백 MB면 충분하다 (디버그 로그는 gzip).
