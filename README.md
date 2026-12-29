# From Black Box to Glass Box

Explaining and Verifying Policy Effects in a Computable General Equilibrium Model of Korea

[English](#english) · [한국어](#한국어)

## English

### To fellow researchers

CGE models are often called “black boxes.” Whenever I heard this, I asked myself a question. If we know all the equations and coefficients in a model, why is it so difficult to explain the results? This study began with that question.

I would like to share the code and the 2020 social accounting matrix (SAM) for Korea that we used in our paper. I hope this will help you spend less time building a model from scratch and more time exploring the questions that interest you.

### The computation chain

In our paper, we examine what happens when the central government transfers 10 trillion won to households in the lowest income quintile without additional financing. Domestic real investment falls by **8.755 trillion won**. How did we get this figure?

We link the equations of the model in the order of calculation and call this the **computation chain**. Following the chain forward, we find the equilibrium. Following it backward, we trace the results through the equations and coefficients to the source data.

### Running the model

You can use either Python or GAMS. Each file contains the model and the same 46-account SAM.

#### Python

Download `GlassBox_CGE.py` and open a terminal in the same folder. You need Python 3.11 or later. We tested the code with Python 3.12 and 3.14.

```bash
python -m pip install "numpy>=2.0" "scipy>=1.13"
python GlassBox_CGE.py
```

In VS Code, select the same Python environment and click Run Python File.

The results are in `glassbox_results/summary.csv` and `glassbox_results/checks.txt`. To save the SAM and account names as CSV files, run `python GlassBox_CGE.py --export-sam`. The amounts in the SAM are in millions of won.

#### GAMS

Save `GlassBox_CGE.gms` in a folder such as `C:\GlassBox`. Use English letters for folder names. Open the file in GAMS Studio and click Run. You need GAMS with CONOPT.

The results are in `glassbox_summary.csv` and `glassbox_checks.txt`.

Both programs recalculate 14 values reported in the paper and perform four numerical checks. The results agree within numerical tolerance.

### An example

What if the government divided the same 10 trillion won between the two lowest income quintiles?

If you use AI in your research, you can try this prompt with the Python file.

> Write a separate program that imports the model from GlassBox_CGE.py. Leave the original file unchanged. Transfer 7 trillion won to households in the first income quintile and 3 trillion won to those in the second. Keep all other assumptions unchanged. Calculate the change in domestic real investment using both the full model and the computation chain. Show the transfer amounts and units used in each calculation and compare the results.

Both methods give the same result. Domestic real investment falls by **8.005 trillion won**. This example is separate from the 14 comparisons with the paper.

### Citation and use

If you use the model, the computation chain, or the SAM in your research, please cite our paper. The paper is available on arXiv: https://arxiv.org/abs/2612.42219. See `CITATION.cff` for details.

The MIT License applies only to the code. If you use the SAM, please acknowledge the data sources listed in Section 12 of `GlassBox_CGE.py` and follow each provider's terms of use.

The programs reproduce the main results of the paper. We have not included household survey microdata or the code used to build the SAM, certify equilibrium uniqueness, or reproduce all the tables and figures.

## 한국어

### 이 코드를 이용하실 연구자들께

CGE 모형은 흔히 ‘블랙박스’라고 불립니다. 저는 이 말을 들을 때마다 한 가지 의문이 들었습니다. 모형의 식과 계수를 모두 알고 있는데도 계산 결과를 설명하기는 왜 어려울까? 이 연구는 이러한 의문에서 시작하였습니다.

저희 논문에 사용한 계산 코드와 2020년 한국의 사회계정행렬(SAM)을 공유하고자 합니다. 모형을 처음부터 구축하는 데 드는 시간을 조금이나마 줄이고, 평소 관심을 가지고 계셨던 문제를 연구하는 데 더 많은 시간을 쓰실 수 있기를 바랍니다.

### 계산 사슬

저희 논문에서는 중앙정부가 별도의 재원을 마련하지 않고 소득 1분위 가계에 10조원을 이전하는 경우를 살펴보았습니다. 국산 실질투자는 **8.755조원** 줄었습니다. 이 숫자는 어떻게 나왔을까요?

저희는 모형의 식을 계산 순서에 따라 연결한 것을 **계산 사슬**(computation chain)이라 부릅니다. 이 사슬을 따라 앞으로는 균형을 구하고, 거꾸로는 계산 결과에서 출발하여 식과 계수를 거쳐 원자료까지 추적합니다.

### 모형 실행하기

Python과 GAMS 가운데 편하신 것을 사용하시면 됩니다. 두 파일에는 같은 모형과 46계정 SAM이 들어 있습니다.

#### Python

`GlassBox_CGE.py`를 내려받아 파일이 있는 폴더에서 터미널을 엽니다. Python 3.11 이상이 필요합니다. 저희는 Python 3.12와 3.14에서 실행해 보았습니다.

```bash
python -m pip install "numpy>=2.0" "scipy>=1.13"
python GlassBox_CGE.py
```

VS Code에서는 패키지를 설치한 Python 환경을 선택하고 Run Python File을 누르시면 됩니다.

계산 결과와 검산 결과는 `glassbox_results` 폴더의 `summary.csv`와 `checks.txt`에 각각 저장됩니다. SAM과 계정명을 CSV 파일로 저장하려면 `python GlassBox_CGE.py --export-sam`을 실행합니다. SAM의 금액 단위는 백만원입니다.

#### GAMS

`GlassBox_CGE.gms`를 `C:\GlassBox`와 같은 영문 경로에 저장한 뒤 GAMS Studio에서 열고 Run을 누릅니다. CONOPT 솔버를 사용할 수 있는 GAMS가 필요합니다.

계산 결과는 `glassbox_summary.csv`에, 검산 결과는 `glassbox_checks.txt`에 저장됩니다.

두 프로그램은 논문에 제시한 14개 값을 다시 계산하고 네 가지 검산을 수행합니다. 두 프로그램으로 구한 값은 허용오차 안에서 일치합니다.

### 한 가지 예

같은 10조원을 소득 1분위와 2분위 가계에 나누어 지급하면 어떻게 될까요?

연구에 AI를 활용하시는 분이라면 Python 파일을 제공하고 다음과 같이 요청해 보셔도 좋겠습니다.

> 원본은 그대로 두고 GlassBox_CGE.py를 불러오는 별도의 프로그램을 작성해 주세요. 1분위 가계에 7조원, 2분위 가계에 3조원을 이전하고 나머지 가정은 그대로 두세요. 전체 모형과 계산 사슬로 국산 실질투자 변화를 각각 구해 주세요. 두 계산에 입력한 이전액과 금액 단위를 보여 주고 결과를 비교해 주세요.

두 방법으로 구한 국산 실질투자 감소액은 모두 **8.005조원**입니다. 이 예는 논문과 대조하는 14개 항목에 포함되지 않습니다.

### 인용과 이용 조건

모형이나 계산 사슬, SAM을 연구에 이용하시면 저희 논문을 인용해 주십시오. 논문은 arXiv에서 보실 수 있습니다: https://arxiv.org/abs/2612.42219. 인용 정보는 `CITATION.cff`에 있습니다.

MIT 라이선스는 코드에만 적용됩니다. SAM을 이용하실 때에는 `GlassBox_CGE.py`의 12절에 정리한 원자료의 출처를 밝히고 각 제공기관의 이용 조건을 따라 주십시오.

공개한 프로그램으로 논문의 주요 결과를 재현할 수 있습니다. 가구별 조사자료는 포함하지 않았습니다. 원자료에서 SAM을 구축하고 균형의 유일성을 인증하는 코드와 논문의 모든 표와 그림을 재현하는 코드도 제외하였습니다.
