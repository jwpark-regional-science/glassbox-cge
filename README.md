# From Black Box to Glass Box

**Explaining and Verifying Policy Effects in a Computable General Equilibrium Model of Korea**

[English](#english) · [한국어](#한국어)

## English

### To fellow researchers

As I worked on this model, I kept coming back to one question. If we know all the equations and coefficients, why is it still so difficult to explain the results?

I share the code and the 2020 benchmark social accounting matrix (SAM) so you can reproduce the main results of our paper. I hope you can spend less time building a model from scratch and more time exploring your own questions.

You can follow the calculations one equation at a time or work with AI to design a new experiment.

**If this code helps you answer a question I never thought to ask, I will feel I have done my part as a researcher.**

### A question to start with

In our simulation, the Korean central government transfers 10 trillion won to households in the lowest income quintile (Q1) without additional financing. Real investment in domestically produced goods falls by 8.755 trillion won. The households receiving the transfer have more income, yet their net savings fall by 4.189 trillion won. Why?

The model applies the negative average saving share of Q1 households in the benchmark year (−0.411) to additional income. Whether these households respond this way in practice is an empirical question.

We link the model’s equations in the order of calculation. We call this sequence the **computation chain**. We follow it forward to solve for equilibrium and backward to trace a result to its equations, coefficients, and data.

### Run the model

The file `GlassBox_CGE.py` contains the computable general equilibrium (CGE) model and Korea’s 2020 social accounting matrix (SAM) with 46 accounts. You need Python 3.11 or later. We tested it with Python 3.12 and 3.14. Open a terminal in the folder containing the file and run these commands.

```bash
python -m pip install "numpy>=2.0" "scipy>=1.13"
python GlassBox_CGE.py
```

You can also select the same Python environment in VS Code and click **Run Python File**. Once the packages are installed, the calculation runs offline without AI or GAMS.

- `glassbox_results/summary.csv` compares 14 calculated values with those in the paper.
- `glassbox_results/checks.txt` reports four numerical checks.
- To inspect the SAM and its account labels, run `python GlassBox_CGE.py --export-sam`. The program also writes `benchmark_sam.csv` and `accounts.csv`. Amounts in the SAM are in **million won**.

The program starts from the completed SAM. It reproduces selected results, including four model settings and the contribution of path P1 under two choices of the omitted equation. It does not rebuild the SAM from the source data, certify equilibrium uniqueness, or reproduce every table and figure.

### Run the model in GAMS

You can also reproduce the main results using GAMS. The file `GlassBox_CGE.gms` contains the model and the same 2020 benchmark SAM. You need GAMS with the CONOPT solver. Python is not required.

Save the file in a folder with an English path, such as `C:\GlassBox`. Open the file in GAMS Studio and click Run.

- `glassbox_summary.csv` compares 14 calculated values with those in the paper.
- `glassbox_checks.txt` reports four numerical checks.

Both the Python and GAMS programs give the same results within the stated tolerances.

### Try a new question with AI

What if the government divided the same 10 trillion won between the two lowest income quintiles? After reproducing the original results, you can give an AI assistant the Python file and ask it to help you design a new experiment.

> Write a separate script that imports `GlassBox_CGE.py`. Keep the original file unchanged. Allocate 7 trillion won to Q1 and 3 trillion won to Q2. Keep all other assumptions the same. Calculate the change in domestic real investment using the full model and the computation chain separately. Show how you entered the transfers in each calculation, check the units, and compare the two results.

In this example, both methods give the same result. Domestic real investment falls by **8.005 trillion won**. This example is outside the 14 comparisons with the paper. Run the script yourself and check that the two methods use the same policy. If the results differ, trace the difference back to the equations and inputs.

### Citation and terms of use

If you use the model, the computation chain, or the SAM in your research, please cite our paper. See `CITATION.cff` for the authors and citation details.

The MIT License covers the program code only. The authors compiled the SAM from the sources listed in Section 12 of `GlassBox_CGE.py`. Please cite the paper and acknowledge the original sources when using the SAM. The source statistics remain subject to their providers’ terms. The file contains no household-level survey data.

---

## 한국어

### 이 코드를 이용하실 연구자들께

이 모형을 연구하면서 저는 한 가지 질문을 거듭했습니다. 모형의 식과 계수를 모두 알고 있는데도 계산 결과를 설명하기는 왜 어려울까?

저희 논문의 주요 결과를 직접 재현해 보실 수 있도록 계산 코드와 2020년 기준 사회계정행렬(SAM)을 공유합니다. 모형을 처음부터 만드는 데 드는 시간을 아껴, 평소 궁금했던 문제를 연구하는 데 더 많은 시간을 쓰실 수 있기를 바랍니다.

식을 하나씩 따라가며 계산 과정을 직접 살펴보셔도 좋고, AI와 함께 새로운 실험을 설계해 보셔도 좋습니다.

**제가 미처 생각하지 못한 질문에 이 코드로 답을 찾으신다면, 저는 연구자로서 제 몫을 다한 셈입니다.**

### 한 가지 물음에서 시작하기

정책실험에서 중앙정부가 별도의 재원을 마련하지 않고 소득 1분위 가계에 10조원을 이전하면 국산 실질투자는 8.755조원 줄어듭니다. 이전금을 받은 가계는 소득이 늘었는데도 순저축이 4.189조원 줄어듭니다. 왜 그럴까요?

모형에서 기준연도 1분위 가계의 평균 저축비중(−0.411)을 추가소득에도 적용하였기 때문입니다. 실제로 소득이 늘 때 1분위 가계가 저축을 어떻게 조정하는지는 따로 살펴보아야 합니다.

저희는 모형의 식을 계산 순서에 따라 연결한 것을 **계산 사슬**이라 부릅니다. 이 사슬을 따라 앞으로는 균형을 구하고, 거꾸로는 계산 결과에서 출발하여 그 값을 구하는 데 쓰인 식과 계수, 자료를 추적합니다.

### 모형 실행하기

`GlassBox_CGE.py` 한 파일에 연산가능일반균형(CGE) 모형과 2020년 한국의 46계정 사회계정행렬(SAM)이 들어 있습니다. Python 3.11 이상이 필요합니다. Python 3.12와 3.14에서 시험하였습니다. 파일이 있는 폴더에서 터미널을 열고 아래 두 명령을 차례로 실행합니다.

```bash
python -m pip install "numpy>=2.0" "scipy>=1.13"
python GlassBox_CGE.py
```

VS Code에서는 같은 Python 환경을 선택하고 **Run Python File**을 눌러도 됩니다. 패키지를 설치한 뒤에는 인터넷 연결이나 AI, GAMS 없이 계산할 수 있습니다.

- `glassbox_results/summary.csv`에서 다시 계산한 값 14개를 논문에 제시한 값과 비교할 수 있습니다.
- `glassbox_results/checks.txt`에서 네 가지 검산 결과를 확인할 수 있습니다.
- SAM과 계정명을 보려면 `python GlassBox_CGE.py --export-sam`을 실행합니다. 결과 폴더에 `benchmark_sam.csv`와 `accounts.csv`가 추가됩니다. SAM의 금액 단위는 **백만원**입니다.

이 프로그램은 완성된 SAM에서 출발하여 네 가지 모형 설정에서 국산 실질투자 변화를 구합니다. 풀이에서 제외하는 식을 바꾸면 같은 경로(P1)의 기여가 어떻게 달라지는지도 두 사례로 확인합니다. 원자료에서 SAM을 구축하는 과정, 균형의 유일성 인증, 논문의 모든 표와 그림을 재현하는 작업은 포함하지 않았습니다.

### GAMS로 모형 실행하기

GAMS를 이용하여 논문의 주요 결과를 재현할 수도 있습니다. `GlassBox_CGE.gms` 파일에는 모형과 함께 동일한 2020년 기준 SAM이 들어 있습니다. CONOPT 솔버를 사용할 수 있는 GAMS가 필요합니다. Python은 필요하지 않습니다.

파일을 `C:\GlassBox`와 같이 영문 경로의 폴더에 저장한 뒤 GAMS Studio에서 열고 Run을 누릅니다.

- `glassbox_summary.csv`에서 다시 계산한 값 14개를 논문에 제시한 값과 비교할 수 있습니다.
- `glassbox_checks.txt`에서 네 가지 검산 결과를 확인할 수 있습니다.

Python과 GAMS로 구한 결과는 허용오차 안에서 일치합니다.

### AI와 함께 새로운 질문을 연구하기

같은 10조원을 소득 1분위와 2분위 가계에 나누어 지급하면 어떻게 될까요? 먼저 논문의 결과를 재현한 뒤, AI에 파이썬 파일을 제공하고 다음과 같이 요청해 볼 수 있습니다.

> 원본은 그대로 두고 `GlassBox_CGE.py`를 불러오는 별도 프로그램을 작성해 주세요. 1분위 가계에 7조원, 2분위 가계에 3조원을 이전하고 다른 가정은 그대로 유지해 주세요. 전체 모형과 계산 사슬로 국산 실질투자 변화를 각각 구해 주세요. 두 계산에 이전액을 어떻게 입력했는지 보여 주고, 금액 단위를 확인한 뒤 결과를 비교해 주세요.

두 방법으로 구한 국산 실질투자 감소액은 모두 **8.005조원**입니다. 이 예는 논문과 대조하는 14개 항목에 포함되지 않습니다. 직접 실행해 두 방법에 같은 정책을 적용했는지 확인해 보십시오. 결과가 다르다면 식과 입력자료를 거슬러 올라가 어디서 차이가 생겼는지 찾아볼 수 있습니다.

### 인용과 이용 조건

모형이나 계산 사슬, SAM을 연구에 이용하시면 저희 논문을 인용해 주십시오. 저자와 인용 정보는 `CITATION.cff`에 있습니다.

MIT 라이선스는 프로그램 코드에만 적용됩니다. 저자들은 `GlassBox_CGE.py`의 12절에 제시한 자료로 SAM을 구축하였습니다. SAM을 이용하실 때에는 논문을 인용하고 원자료의 출처도 밝혀 주십시오. 원통계에는 각 제공기관의 이용 조건이 적용됩니다. 이 파일에는 가구별 조사자료가 들어 있지 않습니다.
