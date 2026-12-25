$title GlassBox CGE - Korea 2020 | Native GAMS replication
$ontext
Run in GAMS Studio or enter  gams GlassBox_CGE.gms  at a command prompt.
All inputs are below. No Excel, GDX input, Python or network connection is needed.
Requires a working GAMS installation with CONOPT (CNS). No user-supplied solver option files.
Input account data: million KRW. All calculations and monetary reports: trillion KRW.
Wage = 1. ER is the trade exchange rate. WK is the return on capital.
Run in a dedicated, writable folder. The first run creates conopt.983 for
solver tolerances. Subsequent runs reuse it. The standard conopt.opt is untouched.

Default: 10 trillion KRW from central government to Q1. The reference checks
are enabled at 10 only. Example for a new run with a different output prefix:
  gams GlassBox_CGE.gms --transfer=5 --prefix=trial5
Set --exportSAM=1 for the SAM and account labels in CSV format.
Set --detail=1 to also write prices and outputs for all sectors at every step.
Use a different --prefix each time to retain earlier results. The named outputs
are recreated in the current working directory. Close open CSVs before a rerun.
Read <prefix>_summary.csv first, then <prefix>_checks.txt and <prefix>_states.csv.
<prefix>_curve.csv contains four continuation paths. <prefix>_paths.csv reports P1.
A PASS checks the listed calculations. It does not certify uniqueness.

Scope: the default replication experiment in GlassBox_CGE.py on its embedded
46-account SAM, single region. Inactive multi-region, shutdown, alternative
shock and tax APIs from Python are outside this runnable replication.
1. SAM and calibration (search for "Calibration begins" to skip the SAM).
2. Simultaneous nonlinear equilibrium and four continuation experiments.
3. Independent chain: fixed-point prices, conditional linear system, bisection.
4. Analytic linearization, two omission choices and P1.
5. Reports and checks. Original data provenance and MIT license at the end.
$offtext

$if not set transfer $set transfer 10
$if not set steps    $set steps 100
$if not set exportSAM $set exportSAM 0
$if not set detail   $set detail 0
$if not set prefix   $set prefix glassbox
option cns=conopt, solvelink=5, limrow=0, limcol=0, solprint=off, sysout=off, decimals=8;
scalar target "Transfer to Q1 in trillion won" / %transfer% /;
abort$(target<0) "The transfer must be nonnegative",target;

set item /
  saving_share_q1 "Q1 net savings / total receipts (benchmark SAM)"
  q1_saving_change "Change in Q1 net savings (base case)"
  inv_benchmark "Domestic real investment: benchmark equilibrium"
  inv_state_a "Domestic real investment: State A"
  inv_policy "Domestic real investment: policy equilibrium"
  fixed_price_effect "Fixed-price effect (State A minus benchmark)"
  price_adjustment_effect "Price-adjustment effect (policy equilibrium minus State A)"
  total_change "Total change in domestic real investment (base case)"
  base_maintained "Baseline closure / saving response maintained"
  base_blocked "Baseline closure / saving response blocked"
  fs_maintained "Fixed foreign savings / saving response maintained"
  fs_blocked "Fixed foreign savings / saving response blocked"
  p1_other "P1 contribution / omitted goods-market equation: Other"
  p1_real_estate "P1 contribution / omitted goods-market equation: Real estate"
/;

set a "SAM accounts followed by auxiliary labels for linear algebra" /
    KOR_00           "Agriculture"
    KOR_01           "Mining"
    KOR_02           "Food"
    KOR_03           "Textile"
    KOR_04           "WoodPaperPrint"
    KOR_05           "CoalPetroleum"
    KOR_06           "Chemicals"
    KOR_07           "NonmetalMinerals"
    KOR_08           "PrimaryMetals"
    KOR_09           "FabricatedMetals"
    KOR_10           "ComputerElectronics"
    KOR_11           "ElectricalEquip"
    KOR_12           "Machinery"
    KOR_13           "TransportEquip"
    KOR_14           "OtherManufacturing"
    KOR_15           "IndustrialServices"
    KOR_16           "ElectricityGasSteam"
    KOR_17           "WaterWasteServices"
    KOR_18           "Construction"
    KOR_19           "TradeServices"
    KOR_20           "TransportServices"
    KOR_21           "FoodAccommodation"
    KOR_22           "ICTMedia"
    KOR_23           "FinanceInsurance"
    KOR_24           "RealEstate"
    KOR_25           "ProfessionalScience"
    KOR_26           "BusinessSupport"
    KOR_27           "PublicAdminDefense"
    KOR_28           "Education"
    KOR_29           "HealthSocialWelfare"
    KOR_30           "ArtsSportsRecreation"
    KOR_31           "OtherServices"
    KOR_32           "Other"
    LAB              "Labor"
    CAP              "Capital"
    FIRM_KOR         "Enterprises"
    HH_KOR_Q1        "Households Q1"
    HH_KOR_Q2        "Households Q2"
    HH_KOR_Q3        "Households Q3"
    HH_KOR_Q4        "Households Q4"
    HH_KOR_Q5        "Households Q5"
    GOV_C            "Central government (with social security funds)"
    GOV_KOR          "Local governments"
    IDT              "Capital account (savings and investment)"
    INV              "Inventories"
    EXT              "Rest of the world"
    pp01*pp33
    retK
    fx
/;
alias(a,b,aa,kk);
sets
 ac(a) "46 economic accounts" / KOR_00*KOR_32, LAB,CAP,FIRM_KOR,HH_KOR_Q1*HH_KOR_Q5,GOV_C,GOV_KOR,IDT,INV,EXT /
 i(ac)  "Goods and industries" / KOR_00*KOR_32 /
 n(ac)  "Institutions" / FIRM_KOR, HH_KOR_Q1*HH_KOR_Q5, GOV_C,GOV_KOR /
 h(n)  "Households" / HH_KOR_Q1*HH_KOR_Q5 /
 gov(n) "Government" / GOV_C,GOV_KOR /
 link(i,a) "Link goods to price coordinates" /
    KOR_00.pp01
    KOR_01.pp02
    KOR_02.pp03
    KOR_03.pp04
    KOR_04.pp05
    KOR_05.pp06
    KOR_06.pp07
    KOR_07.pp08
    KOR_08.pp09
    KOR_09.pp10
    KOR_10.pp11
    KOR_11.pp12
    KOR_12.pp13
    KOR_13.pp14
    KOR_14.pp15
    KOR_15.pp16
    KOR_16.pp17
    KOR_17.pp18
    KOR_18.pp19
    KOR_19.pp20
    KOR_20.pp21
    KOR_21.pp22
    KOR_22.pp23
    KOR_23.pp24
    KOR_24.pp25
    KOR_25.pp26
    KOR_26.pp27
    KOR_27.pp28
    KOR_28.pp29
    KOR_29.pp30
    KOR_30.pp31
    KOR_31.pp32
    KOR_32.pp33
 /
 s "Four combinations of closure and saving response"
   / base_maintained, base_blocked, fs_maintained, fs_blocked /
 fs(s) "Foreign saving fixed" / fs_maintained,fs_blocked /
 blocked(s) "Household saving held at benchmark" / base_blocked,fs_blocked /
 t "Continuation index" / t0*t%steps% /
 stage "Computation chain and independent full-model solution" /benchmark,stateA,policy,full/
 metric "Trillion won, except capital return in percent"
    / INV,SF,EXP,C_Q1*C_Q5,WK_pct,FIRM,HH1*HH5,CENTRAL,GOV_L /
 cm(h,metric) / HH_KOR_Q1.C_Q1,HH_KOR_Q2.C_Q2,HH_KOR_Q3.C_Q3,HH_KOR_Q4.C_Q4,HH_KOR_Q5.C_Q5 /
 sm(n,metric) / FIRM_KOR.FIRM,HH_KOR_Q1.HH1,HH_KOR_Q2.HH2,HH_KOR_Q3.HH3,HH_KOR_Q4.HH4,
                 HH_KOR_Q5.HH5,GOV_C.CENTRAL,GOV_KOR.GOV_L /;
alias(i,j),(n,m),(ac,ac2);
abort$(card(t)<2) "Use at least one continuation step";

* 1. Rows receive, columns pay. All nonzero entries exactly as printed in
*    BENCHMARK_ROWS. The 576 remaining cells are zero by default.
$offlisting
parameter raw(ac,ac2) "2020 SAM in million won" /
  KOR_00.KOR_00                3176668.649403
  KOR_00.KOR_01                2441.826833
  KOR_00.KOR_02                31850145.137616
  KOR_00.KOR_03                52583.267747
  KOR_00.KOR_04                274176.269403
  KOR_00.KOR_05                3955.733305
  KOR_00.KOR_06                393433.320932
  KOR_00.KOR_07                2905.524504
  KOR_00.KOR_08                5155.99935
  KOR_00.KOR_09                5550.583033
  KOR_00.KOR_10                5305.206903
  KOR_00.KOR_11                1496.564108
  KOR_00.KOR_12                4514.658136
  KOR_00.KOR_13                1526.035773
  KOR_00.KOR_14                10586.405766
  KOR_00.KOR_15                298447.135224
  KOR_00.KOR_16                2660.771184
  KOR_00.KOR_17                8987.957173
  KOR_00.KOR_18                232738.797373
  KOR_00.KOR_19                71925.557226
  KOR_00.KOR_20                10314.402687
  KOR_00.KOR_21                8833560.52784
  KOR_00.KOR_22                8559.491698
  KOR_00.KOR_23                8646.842387
  KOR_00.KOR_24                4691.290587
  KOR_00.KOR_25                54204.521315
  KOR_00.KOR_26                10756.356117
  KOR_00.KOR_27                300435.281415
  KOR_00.KOR_28                496886.228633
  KOR_00.KOR_29                788657.099499
  KOR_00.KOR_30                41707.170325
  KOR_00.KOR_31                47769.59461
  KOR_00.KOR_32                2831.223698
  KOR_00.HH_KOR_Q1             1803152.56951
  KOR_00.HH_KOR_Q2             2214636.533543
  KOR_00.HH_KOR_Q3             2796375.384995
  KOR_00.HH_KOR_Q4             3579055.902268
  KOR_00.HH_KOR_Q5             4394587.942033
  KOR_00.IDT                   660343.235849
  KOR_00.INV                   817931
  KOR_00.EXT                   1066790
  KOR_01.KOR_00                1729.658242
  KOR_01.KOR_01                1092.84017
  KOR_01.KOR_02                21088.116175
  KOR_01.KOR_03                2181.561212
  KOR_01.KOR_04                8341.510344
  KOR_01.KOR_05                128243.276818
  KOR_01.KOR_06                199655.738311
  KOR_01.KOR_07                2877016.416982
  KOR_01.KOR_08                240533.431987
  KOR_01.KOR_09                21915.745537
  KOR_01.KOR_10                17879.480662
  KOR_01.KOR_11                3581.593308
  KOR_01.KOR_12                8897.2032
  KOR_01.KOR_13                791.089495
  KOR_01.KOR_14                1624.127997
  KOR_01.KOR_15                6885.496848
  KOR_01.KOR_16                200188.321352
  KOR_01.KOR_17                45966.158284
  KOR_01.KOR_18                202020.965804
  KOR_01.KOR_21                8394.867957
  KOR_01.KOR_24                56.725923
  KOR_01.KOR_25                4588.997403
  KOR_01.KOR_26                8468.790232
  KOR_01.KOR_27                14293.064255
  KOR_01.KOR_28                702.720207
  KOR_01.KOR_29                7287.021889
  KOR_01.KOR_30                1604.229107
  KOR_01.KOR_31                1581.224657
  KOR_01.KOR_32                16.961708
  KOR_01.HH_KOR_Q1             653.824263
  KOR_01.HH_KOR_Q2             849.782387
  KOR_01.HH_KOR_Q3             896.669502
  KOR_01.HH_KOR_Q4             938.983008
  KOR_01.HH_KOR_Q5             1090.404772
  KOR_01.INV                   -169205
  KOR_01.EXT                   121739
  KOR_02.KOR_00                9282294.285122
  KOR_02.KOR_01                11033.052208
  KOR_02.KOR_02                17156498.36
  KOR_02.KOR_03                61001.922682
  KOR_02.KOR_04                58675.36145
  KOR_02.KOR_05                10221.632371
  KOR_02.KOR_06                1035933.543074
  KOR_02.KOR_07                27205.520608
  KOR_02.KOR_08                66166.089673
  KOR_02.KOR_09                84512.766435
  KOR_02.KOR_10                24694.23182
  KOR_02.KOR_11                18106.763155
  KOR_02.KOR_12                57932.119798
  KOR_02.KOR_14                8738.148693
  KOR_02.KOR_15                382788.801916
  KOR_02.KOR_16                235481.629905
  KOR_02.KOR_17                67913.50648
  KOR_02.KOR_18                25030.308157
  KOR_02.KOR_19                1877807.771672
  KOR_02.KOR_20                216232.96844
  KOR_02.KOR_21                38944306.580116
  KOR_02.KOR_22                193058.456728
  KOR_02.KOR_23                143943.883735
  KOR_02.KOR_24                20952.521913
  KOR_02.KOR_25                1082270.246825
  KOR_02.KOR_26                453996.580314
  KOR_02.KOR_27                1138359.637431
  KOR_02.KOR_28                2414664.775957
  KOR_02.KOR_29                2297035.982829
  KOR_02.KOR_30                1757680.604594
  KOR_02.KOR_31                909942.348121
  KOR_02.KOR_32                43341.039592
  KOR_02.HH_KOR_Q1             6893635.015176
  KOR_02.HH_KOR_Q2             8688106.873882
  KOR_02.HH_KOR_Q3             10865033.876154
  KOR_02.HH_KOR_Q4             13417768.699652
  KOR_02.HH_KOR_Q5             16284338.093319
  KOR_02.INV                   299871
  KOR_02.EXT                   9380744
  KOR_03.KOR_00                670135.519621
  KOR_03.KOR_01                15935.950392
  KOR_03.KOR_02                136758.167486
  KOR_03.KOR_03                10436555.122672
  KOR_03.KOR_04                642974.224562
  KOR_03.KOR_05                124841.8543
  KOR_03.KOR_06                1273212.83191
  KOR_03.KOR_07                118698.337471
  KOR_03.KOR_08                210401.472189
  KOR_03.KOR_09                365949.426649
  KOR_03.KOR_10                142526.038295
  KOR_03.KOR_11                115596.206229
  KOR_03.KOR_12                113873.805598
  KOR_03.KOR_13                952869.469934
  KOR_03.KOR_14                1392312.690547
  KOR_03.KOR_15                2342120.98195
  KOR_03.KOR_16                55715.559301
  KOR_03.KOR_17                274182.29241
  KOR_03.KOR_18                87315.234279
  KOR_03.KOR_19                1944976.930696
  KOR_03.KOR_20                2063690.905008
  KOR_03.KOR_21                1431601.211401
  KOR_03.KOR_22                218379.066805
  KOR_03.KOR_23                154278.62031
  KOR_03.KOR_24                216466.742041
  KOR_03.KOR_25                504867.81783
  KOR_03.KOR_26                1118313.894525
  KOR_03.KOR_27                1059728.343219
  KOR_03.KOR_28                234644.772853
  KOR_03.KOR_29                1074049.266016
  KOR_03.KOR_30                541475.091331
  KOR_03.KOR_31                955609.218942
  KOR_03.KOR_32                16250.602252
  KOR_03.HH_KOR_Q1             1012419.320938
  KOR_03.HH_KOR_Q2             1941169.299956
  KOR_03.HH_KOR_Q3             2972602.458188
  KOR_03.HH_KOR_Q4             4360590.82753
  KOR_03.HH_KOR_Q5             6561957.285662
  KOR_03.IDT                   140873.138703
  KOR_03.INV                   -335531
  KOR_03.EXT                   14379305
  KOR_04.KOR_00                898203.891826
  KOR_04.KOR_01                8762.997979
  KOR_04.KOR_02                2848960.182
  KOR_04.KOR_03                199600.978945
  KOR_04.KOR_04                10614381.354849
  KOR_04.KOR_05                132492.412106
  KOR_04.KOR_06                1617939.454585
  KOR_04.KOR_07                358843.069015
  KOR_04.KOR_08                212023.682695
  KOR_04.KOR_09                822873.688836
  KOR_04.KOR_10                128358.661555
  KOR_04.KOR_11                407633.084091
  KOR_04.KOR_12                257400.06227
  KOR_04.KOR_13                65515.218207
  KOR_04.KOR_14                1287532.859856
  KOR_04.KOR_15                263135.025908
  KOR_04.KOR_16                187461.703882
  KOR_04.KOR_17                8394.048723
  KOR_04.KOR_18                4159060.373503
  KOR_04.KOR_19                4102094.838276
  KOR_04.KOR_20                960230.114463
  KOR_04.KOR_21                1398539.875697
  KOR_04.KOR_22                1766123.460509
  KOR_04.KOR_23                1593578.413059
  KOR_04.KOR_24                210672.294352
  KOR_04.KOR_25                3523567.545366
  KOR_04.KOR_26                459141.006846
  KOR_04.KOR_27                938385.291683
  KOR_04.KOR_28                798971.68398
  KOR_04.KOR_29                1331642.175256
  KOR_04.KOR_30                198967.501601
  KOR_04.KOR_31                724388.544231
  KOR_04.KOR_32                8889.602603
  KOR_04.HH_KOR_Q1             171128.883841
  KOR_04.HH_KOR_Q2             201504.456683
  KOR_04.HH_KOR_Q3             240565.052782
  KOR_04.HH_KOR_Q4             288176.185602
  KOR_04.HH_KOR_Q5             385236.322337
  KOR_04.INV                   -28415
  KOR_04.EXT                   3840427
  KOR_05.KOR_00                1113733.003072
  KOR_05.KOR_01                62817.826302
  KOR_05.KOR_02                174255.85607
  KOR_05.KOR_03                60625.046481
  KOR_05.KOR_04                135381.31274
  KOR_05.KOR_05                2491570.843382
  KOR_05.KOR_06                11959438.90016
  KOR_05.KOR_07                1122850.822931
  KOR_05.KOR_08                391261.593806
  KOR_05.KOR_09                271045.601611
  KOR_05.KOR_10                50911.287275
  KOR_05.KOR_11                159900.503765
  KOR_05.KOR_12                160880.245012
  KOR_05.KOR_13                253311.974873
  KOR_05.KOR_14                26789.689761
  KOR_05.KOR_15                335963.131218
  KOR_05.KOR_16                1884462.419914
  KOR_05.KOR_17                369384.382898
  KOR_05.KOR_18                2638816.777124
  KOR_05.KOR_19                5671454.279877
  KOR_05.KOR_20                12726441.877578
  KOR_05.KOR_21                1116581.691643
  KOR_05.KOR_22                194297.043715
  KOR_05.KOR_23                89024.701103
  KOR_05.KOR_24                519450.601664
  KOR_05.KOR_25                1888792.92748
  KOR_05.KOR_26                440830.796758
  KOR_05.KOR_27                1854341.538752
  KOR_05.KOR_28                1082874.771452
  KOR_05.KOR_29                882878.17343
  KOR_05.KOR_30                161023.931968
  KOR_05.KOR_31                506885.673611
  KOR_05.KOR_32                14523.843816
  KOR_05.HH_KOR_Q1             745414.166925
  KOR_05.HH_KOR_Q2             1468780.559485
  KOR_05.HH_KOR_Q3             2308242.957631
  KOR_05.HH_KOR_Q4             3083541.280513
  KOR_05.HH_KOR_Q5             5830671.964202
  KOR_05.INV                   -49497
  KOR_05.EXT                   32744700
  KOR_06.KOR_00                3937092.448881
  KOR_06.KOR_01                154088.637292
  KOR_06.KOR_02                3476672.311124
  KOR_06.KOR_03                4905326.02191
  KOR_06.KOR_04                2897372.14765
  KOR_06.KOR_05                1990057.165336
  KOR_06.KOR_06                53691615.695807
  KOR_06.KOR_07                1506768.608275
  KOR_06.KOR_08                1471180.44942
  KOR_06.KOR_09                5431266.008148
  KOR_06.KOR_10                8288512.674164
  KOR_06.KOR_11                7006697.576732
  KOR_06.KOR_12                3903852.247888
  KOR_06.KOR_13                13756814.637915
  KOR_06.KOR_14                2150494.15009
  KOR_06.KOR_15                1278513.284921
  KOR_06.KOR_16                1895784.424716
  KOR_06.KOR_17                1425448.837053
  KOR_06.KOR_18                10749708.301552
  KOR_06.KOR_19                5457506.550648
  KOR_06.KOR_20                1343843.625121
  KOR_06.KOR_21                3911015.555703
  KOR_06.KOR_22                655078.862684
  KOR_06.KOR_23                125346.51031
  KOR_06.KOR_24                316930.786289
  KOR_06.KOR_25                5964716.620547
  KOR_06.KOR_26                2734012.618118
  KOR_06.KOR_27                1379488.44933
  KOR_06.KOR_28                964337.198417
  KOR_06.KOR_29                16754093.95885
  KOR_06.KOR_30                548446.51203
  KOR_06.KOR_31                2855982.215968
  KOR_06.KOR_32                21959.315541
  KOR_06.HH_KOR_Q1             597782.956802
  KOR_06.HH_KOR_Q2             809676.41356
  KOR_06.HH_KOR_Q3             1012427.073019
  KOR_06.HH_KOR_Q4             1298901.384562
  KOR_06.HH_KOR_Q5             1990152.763628
  KOR_06.INV                   830078
  KOR_06.EXT                   97676120
  KOR_07.KOR_00                34625.514073
  KOR_07.KOR_01                8296.747645
  KOR_07.KOR_02                806565.89389
  KOR_07.KOR_03                28336.449633
  KOR_07.KOR_04                63950.4484
  KOR_07.KOR_05                117773.475085
  KOR_07.KOR_06                1079196.79515
  KOR_07.KOR_07                4788501.33293
  KOR_07.KOR_08                2126926.607578
  KOR_07.KOR_09                477465.609552
  KOR_07.KOR_10                1702922.205593
  KOR_07.KOR_11                668551.604918
  KOR_07.KOR_12                276425.457289
  KOR_07.KOR_13                1147638.747449
  KOR_07.KOR_14                202046.406988
  KOR_07.KOR_15                93272.231896
  KOR_07.KOR_17                139333.697027
  KOR_07.KOR_18                20979917.359032
  KOR_07.KOR_19                143891.28215
  KOR_07.KOR_20                80907.853744
  KOR_07.KOR_21                388617.674954
  KOR_07.KOR_22                10313.297443
  KOR_07.KOR_23                3078.440701
  KOR_07.KOR_24                33627.796841
  KOR_07.KOR_25                161545.215613
  KOR_07.KOR_26                157951.719274
  KOR_07.KOR_27                303839.920102
  KOR_07.KOR_28                129537.849627
  KOR_07.KOR_29                65922.289993
  KOR_07.KOR_30                105346.177162
  KOR_07.KOR_31                38286.468329
  KOR_07.KOR_32                3317.429939
  KOR_07.INV                   35349
  KOR_07.EXT                   5090499
  KOR_08.KOR_00                75729.569614
  KOR_08.KOR_01                8382.903014
  KOR_08.KOR_02                18351.947437
  KOR_08.KOR_04                32804.327472
  KOR_08.KOR_05                487893.563009
  KOR_08.KOR_06                1220253.034996
  KOR_08.KOR_07                589219.973933
  KOR_08.KOR_08                25675176.833481
  KOR_08.KOR_09                15812696.333808
  KOR_08.KOR_10                3455782.566017
  KOR_08.KOR_11                9063752.977492
  KOR_08.KOR_12                8152087.701258
  KOR_08.KOR_13                12574613.688965
  KOR_08.KOR_14                1275805.955991
  KOR_08.KOR_15                638268.915013
  KOR_08.KOR_16                321268.184987
  KOR_08.KOR_17                112297.653819
  KOR_08.KOR_18                15682289.060615
  KOR_08.KOR_20                23990.430165
  KOR_08.KOR_21                17603.883684
  KOR_08.KOR_25                303028.738766
  KOR_08.KOR_26                519.451231
  KOR_08.KOR_27                2512.833884
  KOR_08.KOR_29                235533.502115
  KOR_08.KOR_32                6323.969232
  KOR_08.INV                   -823866
  KOR_08.EXT                   41689757
  KOR_09.KOR_00                91395.147225
  KOR_09.KOR_01                81080.516027
  KOR_09.KOR_02                1725499.545849
  KOR_09.KOR_03                106818.834728
  KOR_09.KOR_04                474304.804422
  KOR_09.KOR_05                2628580.581974
  KOR_09.KOR_06                2108703.586661
  KOR_09.KOR_07                515280.558888
  KOR_09.KOR_08                1231365.320863
  KOR_09.KOR_09                14997256.285316
  KOR_09.KOR_10                1807143.150773
  KOR_09.KOR_11                3862186.116552
  KOR_09.KOR_12                14269233.800525
  KOR_09.KOR_13                14490289.919946
  KOR_09.KOR_14                1243969.088839
  KOR_09.KOR_15                836543.730609
  KOR_09.KOR_16                669633.669676
  KOR_09.KOR_17                408974.537342
  KOR_09.KOR_18                17961111.49645
  KOR_09.KOR_19                1071212.253315
  KOR_09.KOR_20                640269.63111
  KOR_09.KOR_21                1127192.080525
  KOR_09.KOR_22                159658.443554
  KOR_09.KOR_23                117107.864081
  KOR_09.KOR_24                105159.331322
  KOR_09.KOR_25                888437.524384
  KOR_09.KOR_26                741348.759014
  KOR_09.KOR_27                1492812.266678
  KOR_09.KOR_28                413370.193203
  KOR_09.KOR_29                395325.11008
  KOR_09.KOR_30                195723.402535
  KOR_09.KOR_31                906764.058284
  KOR_09.KOR_32                16634.612911
  KOR_09.HH_KOR_Q1             65262.497622
  KOR_09.HH_KOR_Q2             110827.924675
  KOR_09.HH_KOR_Q3             158672.533635
  KOR_09.HH_KOR_Q4             219781.167267
  KOR_09.HH_KOR_Q5             360485.662547
  KOR_09.IDT                   5876919.990592
  KOR_09.INV                   -170398
  KOR_09.EXT                   11234080
  KOR_10.KOR_00                181584.795358
  KOR_10.KOR_01                8795.266538
  KOR_10.KOR_02                121275.182767
  KOR_10.KOR_03                31529.41658
  KOR_10.KOR_04                197033.985324
  KOR_10.KOR_05                762787.55401
  KOR_10.KOR_06                582417.529558
  KOR_10.KOR_07                76838.587709
  KOR_10.KOR_08                333800.966422
  KOR_10.KOR_09                959220.101657
  KOR_10.KOR_10                52786712.320799
  KOR_10.KOR_11                7621241.076727
  KOR_10.KOR_12                5988039.193176
  KOR_10.KOR_13                5128154.799277
  KOR_10.KOR_14                199644.679026
  KOR_10.KOR_15                1907720.485481
  KOR_10.KOR_16                937051.627178
  KOR_10.KOR_17                319464.89386
  KOR_10.KOR_18                725304.569023
  KOR_10.KOR_19                2635813.07926
  KOR_10.KOR_20                642490.172081
  KOR_10.KOR_21                1019361.251141
  KOR_10.KOR_22                4217178.432416
  KOR_10.KOR_23                397508.630693
  KOR_10.KOR_24                539187.5211
  KOR_10.KOR_25                8994542.331553
  KOR_10.KOR_26                1110410.742803
  KOR_10.KOR_27                721870.998481
  KOR_10.KOR_28                1186916.842688
  KOR_10.KOR_29                1800734.021294
  KOR_10.KOR_30                341603.268437
  KOR_10.KOR_31                2121995.76969
  KOR_10.KOR_32                51306.47006
  KOR_10.HH_KOR_Q1             1029682.445948
  KOR_10.HH_KOR_Q2             1597061.482377
  KOR_10.HH_KOR_Q3             2114840.313987
  KOR_10.HH_KOR_Q4             2725667.986458
  KOR_10.HH_KOR_Q5             3654019.478894
  KOR_10.IDT                   11803276.73017
  KOR_10.INV                   4533250
  KOR_10.EXT                   182561366
  KOR_11.KOR_00                123336.121725
  KOR_11.KOR_01                55548.679731
  KOR_11.KOR_02                77898.998085
  KOR_11.KOR_03                47106.831178
  KOR_11.KOR_04                146023.508313
  KOR_11.KOR_05                421251.731134
  KOR_11.KOR_06                399179.328987
  KOR_11.KOR_07                232742.744763
  KOR_11.KOR_08                320846.766084
  KOR_11.KOR_09                953340.479053
  KOR_11.KOR_10                2983920.232679
  KOR_11.KOR_11                17351162.909988
  KOR_11.KOR_12                4433530.077519
  KOR_11.KOR_13                10421960.989426
  KOR_11.KOR_14                219809.662716
  KOR_11.KOR_15                972816.912437
  KOR_11.KOR_16                1431406.583655
  KOR_11.KOR_17                609580.730413
  KOR_11.KOR_18                11982236.759341
  KOR_11.KOR_19                1528397.134272
  KOR_11.KOR_20                1653231.502529
  KOR_11.KOR_21                1783158.693278
  KOR_11.KOR_22                1956023.34583
  KOR_11.KOR_23                246336.963134
  KOR_11.KOR_24                617993.567506
  KOR_11.KOR_25                4252552.729366
  KOR_11.KOR_26                1571970.008723
  KOR_11.KOR_27                651291.028771
  KOR_11.KOR_28                579198.994931
  KOR_11.KOR_29                504447.42023
  KOR_11.KOR_30                296325.23468
  KOR_11.KOR_31                1836366.073756
  KOR_11.KOR_32                8578.816357
  KOR_11.HH_KOR_Q1             419546.608568
  KOR_11.HH_KOR_Q2             712468.594157
  KOR_11.HH_KOR_Q3             1020042.532616
  KOR_11.HH_KOR_Q4             1412885.603733
  KOR_11.HH_KOR_Q5             2317418.772941
  KOR_11.IDT                   9129903.327394
  KOR_11.INV                   319409
  KOR_11.EXT                   33530111
  KOR_12.KOR_00                130845.495923
  KOR_12.KOR_01                110933.030149
  KOR_12.KOR_02                265869.103734
  KOR_12.KOR_03                15482.405161
  KOR_12.KOR_04                76495.035406
  KOR_12.KOR_05                1348233.08769
  KOR_12.KOR_06                566510.308695
  KOR_12.KOR_07                161840.386782
  KOR_12.KOR_08                476240.348089
  KOR_12.KOR_09                1807234.562825
  KOR_12.KOR_10                1531897.27731
  KOR_12.KOR_11                782085.715429
  KOR_12.KOR_12                18251032.979187
  KOR_12.KOR_13                4448300.235956
  KOR_12.KOR_14                46874.112624
  KOR_12.KOR_15                889902.346618
  KOR_12.KOR_16                668590.837072
  KOR_12.KOR_17                817501.297081
  KOR_12.KOR_18                6624737.993483
  KOR_12.KOR_19                444693.968881
  KOR_12.KOR_20                435433.912524
  KOR_12.KOR_21                231123.974082
  KOR_12.KOR_22                62788.007703
  KOR_12.KOR_23                26697.182382
  KOR_12.KOR_24                181964.646369
  KOR_12.KOR_25                1080489.28642
  KOR_12.KOR_26                274220.706701
  KOR_12.KOR_27                381562.048782
  KOR_12.KOR_28                245241.052986
  KOR_12.KOR_29                202945.662159
  KOR_12.KOR_30                78739.671596
  KOR_12.KOR_31                92721.356421
  KOR_12.KOR_32                5249.357423
  KOR_12.HH_KOR_Q1             129559.277057
  KOR_12.HH_KOR_Q2             220015.879283
  KOR_12.HH_KOR_Q3             314997.119256
  KOR_12.HH_KOR_Q4             436310.134904
  KOR_12.HH_KOR_Q5             715637.0585
  KOR_12.IDT                   48069840.137358
  KOR_12.INV                   71217
  KOR_12.EXT                   55425369
  KOR_13.KOR_00                162807.82042
  KOR_13.KOR_01                104706.545583
  KOR_13.KOR_02                28309.001406
  KOR_13.KOR_03                11388.801479
  KOR_13.KOR_04                77919.810961
  KOR_13.KOR_05                235609.243844
  KOR_13.KOR_06                276474.855299
  KOR_13.KOR_07                186074.340845
  KOR_13.KOR_08                129990.248145
  KOR_13.KOR_09                227891.448858
  KOR_13.KOR_10                7761.744362
  KOR_13.KOR_11                46450.126456
  KOR_13.KOR_12                504034.624445
  KOR_13.KOR_13                63368423.971679
  KOR_13.KOR_14                16154.946882
  KOR_13.KOR_15                2506352.148473
  KOR_13.KOR_16                86976.919266
  KOR_13.KOR_17                512195.815353
  KOR_13.KOR_18                33748.098646
  KOR_13.KOR_19                689723.493997
  KOR_13.KOR_20                5999229.752925
  KOR_13.KOR_21                127692.640642
  KOR_13.KOR_22                109511.872282
  KOR_13.KOR_23                22521.650779
  KOR_13.KOR_24                42908.728248
  KOR_13.KOR_25                950041.008947
  KOR_13.KOR_26                604175.401715
  KOR_13.KOR_27                1433656.03474
  KOR_13.KOR_28                142061.367544
  KOR_13.KOR_29                202754.589225
  KOR_13.KOR_30                79044.102855
  KOR_13.KOR_31                6901987.438701
  KOR_13.KOR_32                3423.47494
  KOR_13.HH_KOR_Q1             1415038.866106
  KOR_13.HH_KOR_Q2             2920511.34203
  KOR_13.HH_KOR_Q3             4722059.733759
  KOR_13.HH_KOR_Q4             6386205.862204
  KOR_13.HH_KOR_Q5             12282359.563424
  KOR_13.IDT                   30421244.562536
  KOR_13.INV                   594625
  KOR_13.EXT                   93628059
  KOR_14.KOR_00                11993.020881
  KOR_14.KOR_01                1975.013451
  KOR_14.KOR_02                177665.738275
  KOR_14.KOR_03                73212.004395
  KOR_14.KOR_04                30806.914484
  KOR_14.KOR_05                14119.2997
  KOR_14.KOR_06                27510.967401
  KOR_14.KOR_07                5440.976406
  KOR_14.KOR_08                12584.309763
  KOR_14.KOR_09                32898.991444
  KOR_14.KOR_10                17802.232066
  KOR_14.KOR_11                11367.312409
  KOR_14.KOR_12                22245.250479
  KOR_14.KOR_13                10425.240715
  KOR_14.KOR_14                625846.102625
  KOR_14.KOR_15                123428.080287
  KOR_14.KOR_16                11281.52141
  KOR_14.KOR_17                131716.480836
  KOR_14.KOR_18                2277359.796973
  KOR_14.KOR_19                845345.874319
  KOR_14.KOR_20                181221.387076
  KOR_14.KOR_21                2034054.0862
  KOR_14.KOR_22                320422.182823
  KOR_14.KOR_23                199006.035698
  KOR_14.KOR_24                718525.881343
  KOR_14.KOR_25                1267699.880912
  KOR_14.KOR_26                716829.398451
  KOR_14.KOR_27                567676.167313
  KOR_14.KOR_28                1979213.377935
  KOR_14.KOR_29                705965.020555
  KOR_14.KOR_30                731866.170855
  KOR_14.KOR_31                711654.356162
  KOR_14.KOR_32                9905.37658
  KOR_14.HH_KOR_Q1             308569.811607
  KOR_14.HH_KOR_Q2             519957.450359
  KOR_14.HH_KOR_Q3             761361.209228
  KOR_14.HH_KOR_Q4             1090444.259463
  KOR_14.HH_KOR_Q5             1766577.509623
  KOR_14.IDT                   3804563.309503
  KOR_14.INV                   342525
  KOR_14.EXT                   3255487
  KOR_15.KOR_00                308647.156149
  KOR_15.KOR_01                99055.081846
  KOR_15.KOR_02                3963196.352758
  KOR_15.KOR_03                3352992.029228
  KOR_15.KOR_04                1399632.525948
  KOR_15.KOR_05                524571.631137
  KOR_15.KOR_06                6938403.575103
  KOR_15.KOR_07                1134364.679577
  KOR_15.KOR_08                3183818.593231
  KOR_15.KOR_09                4558012.277647
  KOR_15.KOR_10                11965846.085985
  KOR_15.KOR_11                3355443.991014
  KOR_15.KOR_12                7406409.090633
  KOR_15.KOR_13                6093720.74699
  KOR_15.KOR_14                1379747.365387
  KOR_15.KOR_15                6646796.443925
  KOR_15.KOR_16                528973.707377
  KOR_15.KOR_17                354776.719138
  KOR_15.KOR_18                212510.215495
  KOR_15.KOR_19                599134.069005
  KOR_15.KOR_20                106474.862727
  KOR_15.KOR_21                104337.537939
  KOR_15.KOR_22                209925.488572
  KOR_15.KOR_23                55417.468512
  KOR_15.KOR_24                65738.542306
  KOR_15.KOR_25                290128.771681
  KOR_15.KOR_26                877307.551125
  KOR_15.KOR_27                278815.298416
  KOR_15.KOR_28                276008.749972
  KOR_15.KOR_29                1286063.101156
  KOR_15.KOR_30                110596.730105
  KOR_15.KOR_31                57849.796085
  KOR_15.KOR_32                1465.074412
  KOR_15.HH_KOR_Q1             1342.644721
  KOR_15.HH_KOR_Q2             2771.096421
  KOR_15.HH_KOR_Q3             4480.476634
  KOR_15.HH_KOR_Q4             6059.484157
  KOR_15.HH_KOR_Q5             11653.987485
  KOR_15.EXT                   3546024
  KOR_16.KOR_00                1023197.226664
  KOR_16.KOR_01                193195.848723
  KOR_16.KOR_02                1858543.742257
  KOR_16.KOR_03                875951.674615
  KOR_16.KOR_04                1776941.278281
  KOR_16.KOR_05                2730467.004629
  KOR_16.KOR_06                9247108.423427
  KOR_16.KOR_07                1588275.784927
  KOR_16.KOR_08                7633747.180866
  KOR_16.KOR_09                2987127.25256
  KOR_16.KOR_10                6622461.480996
  KOR_16.KOR_11                1280890.03451
  KOR_16.KOR_12                1523300.440447
  KOR_16.KOR_13                2103407.622014
  KOR_16.KOR_14                95550.347907
  KOR_16.KOR_15                430395.363557
  KOR_16.KOR_16                9773501.954391
  KOR_16.KOR_17                652230.479149
  KOR_16.KOR_18                538832.920042
  KOR_16.KOR_19                2679539.560867
  KOR_16.KOR_20                2576924.627449
  KOR_16.KOR_21                1139925.719737
  KOR_16.KOR_22                865126.750287
  KOR_16.KOR_23                725878.228151
  KOR_16.KOR_24                1462198.999733
  KOR_16.KOR_25                4291155.489302
  KOR_16.KOR_26                298402.887811
  KOR_16.KOR_27                730100.185981
  KOR_16.KOR_28                2562565.110284
  KOR_16.KOR_29                1622052.970156
  KOR_16.KOR_30                694463.45183
  KOR_16.KOR_31                552706.902038
  KOR_16.KOR_32                1794.288013
  KOR_16.HH_KOR_Q1             2714651.936069
  KOR_16.HH_KOR_Q2             3528262.155408
  KOR_16.HH_KOR_Q3             3722935.564475
  KOR_16.HH_KOR_Q4             3898619.532269
  KOR_16.HH_KOR_Q5             4527316.580177
  KOR_16.EXT                   121725
  KOR_17.KOR_00                108612.76832
  KOR_17.KOR_01                14673.830113
  KOR_17.KOR_02                811319.628757
  KOR_17.KOR_03                379948.492618
  KOR_17.KOR_04                476928.340686
  KOR_17.KOR_05                125063.241191
  KOR_17.KOR_06                3160791.410422
  KOR_17.KOR_07                531733.97735
  KOR_17.KOR_08                4168403.959501
  KOR_17.KOR_09                846712.785885
  KOR_17.KOR_10                255803.147965
  KOR_17.KOR_11                239025.930047
  KOR_17.KOR_12                644687.652766
  KOR_17.KOR_13                380332.404592
  KOR_17.KOR_14                52543.736767
  KOR_17.KOR_15                199641.583042
  KOR_17.KOR_16                311352.620032
  KOR_17.KOR_17                1920211.786107
  KOR_17.KOR_18                295367.702291
  KOR_17.KOR_19                171125.302668
  KOR_17.KOR_20                567177.263714
  KOR_17.KOR_21                2302660.764054
  KOR_17.KOR_22                343853.230207
  KOR_17.KOR_23                337761.821243
  KOR_17.KOR_24                1352240.611044
  KOR_17.KOR_25                850071.987101
  KOR_17.KOR_26                350684.493538
  KOR_17.KOR_27                1072502.449818
  KOR_17.KOR_28                1215202.609911
  KOR_17.KOR_29                2125070.487666
  KOR_17.KOR_30                340789.785719
  KOR_17.KOR_31                533095.781602
  KOR_17.KOR_32                6796.736545
  KOR_17.HH_KOR_Q1             755200.209361
  KOR_17.HH_KOR_Q2             981541.789222
  KOR_17.HH_KOR_Q3             1035698.787153
  KOR_17.HH_KOR_Q4             1084573.03416
  KOR_17.HH_KOR_Q5             1259472.85682
  KOR_17.GOV_C                 835977.921655
  KOR_17.GOV_KOR               744306.078345
  KOR_17.EXT                   394992
  KOR_18.KOR_00                191016.586381
  KOR_18.KOR_01                45182.283617
  KOR_18.KOR_02                178049.407053
  KOR_18.KOR_03                29626.147874
  KOR_18.KOR_04                88725.608643
  KOR_18.KOR_05                201821.490305
  KOR_18.KOR_06                468557.109502
  KOR_18.KOR_07                65301.618781
  KOR_18.KOR_08                264302.321638
  KOR_18.KOR_09                229663.403821
  KOR_18.KOR_10                150272.562962
  KOR_18.KOR_11                162273.297328
  KOR_18.KOR_12                130469.862408
  KOR_18.KOR_13                35857.174773
  KOR_18.KOR_14                26364.767528
  KOR_18.KOR_15                28531.902035
  KOR_18.KOR_16                614690.893827
  KOR_18.KOR_17                182170.410696
  KOR_18.KOR_18                37195.356443
  KOR_18.KOR_19                706309.87966
  KOR_18.KOR_20                276659.304707
  KOR_18.KOR_21                1146238.792795
  KOR_18.KOR_22                505328.504954
  KOR_18.KOR_23                104214.136228
  KOR_18.KOR_24                9340490.660827
  KOR_18.KOR_25                1268198.917576
  KOR_18.KOR_26                523444.53158
  KOR_18.KOR_27                1660354.792679
  KOR_18.KOR_28                269644.356054
  KOR_18.KOR_29                188382.968356
  KOR_18.KOR_30                216776.574923
  KOR_18.KOR_31                270249.890873
  KOR_18.KOR_32                12868.008079
  KOR_18.IDT                   261037601.475094
  KOR_18.INV                   370730
  KOR_18.EXT                   169311
  KOR_19.KOR_00                3426182.705208
  KOR_19.KOR_01                72691.605781
  KOR_19.KOR_02                11192530.599847
  KOR_19.KOR_03                5611180.342108
  KOR_19.KOR_04                3181769.305497
  KOR_19.KOR_05                1392268.610298
  KOR_19.KOR_06                12171474.977191
  KOR_19.KOR_07                1853696.013645
  KOR_19.KOR_08                3438350.582368
  KOR_19.KOR_09                3895284.844318
  KOR_19.KOR_10                11796408.074009
  KOR_19.KOR_11                5348482.395482
  KOR_19.KOR_12                6140644.25768
  KOR_19.KOR_13                10409453.338402
  KOR_19.KOR_14                2553320.161471
  KOR_19.KOR_15                1926527.313038
  KOR_19.KOR_16                1802320.91045
  KOR_19.KOR_17                850335.939647
  KOR_19.KOR_18                10584114.988069
  KOR_19.KOR_19                15324872.581081
  KOR_19.KOR_20                2676809.645732
  KOR_19.KOR_21                13425021.778747
  KOR_19.KOR_22                9093261.956333
  KOR_19.KOR_23                569318.535341
  KOR_19.KOR_24                649831.72392
  KOR_19.KOR_25                4757135.782062
  KOR_19.KOR_26                2041076.916543
  KOR_19.KOR_27                2172863.736035
  KOR_19.KOR_28                2179964.429351
  KOR_19.KOR_29                11503317.024413
  KOR_19.KOR_30                1410928.419453
  KOR_19.KOR_31                3470931.826348
  KOR_19.KOR_32                39034.343656
  KOR_19.HH_KOR_Q1             10439628.926171
  KOR_19.HH_KOR_Q2             15969606.361904
  KOR_19.HH_KOR_Q3             22079341.667816
  KOR_19.HH_KOR_Q4             28882279.811955
  KOR_19.HH_KOR_Q5             43420729.292757
  KOR_19.IDT                   20560907.275874
  KOR_19.INV                   367167
  KOR_19.EXT                   36069987
  KOR_20.KOR_00                1164410.453605
  KOR_20.KOR_01                621978.600254
  KOR_20.KOR_02                4624175.918875
  KOR_20.KOR_03                1962097.163881
  KOR_20.KOR_04                1944352.973266
  KOR_20.KOR_05                1410751.27878
  KOR_20.KOR_06                8134226.21295
  KOR_20.KOR_07                4496422.609412
  KOR_20.KOR_08                4025564.046623
  KOR_20.KOR_09                2878159.743233
  KOR_20.KOR_10                2918136.147056
  KOR_20.KOR_11                2077733.143546
  KOR_20.KOR_12                2999978.281252
  KOR_20.KOR_13                2761595.976951
  KOR_20.KOR_14                802741.185263
  KOR_20.KOR_15                1178115.048234
  KOR_20.KOR_16                526074.043481
  KOR_20.KOR_17                2155595.394775
  KOR_20.KOR_18                2746111.288104
  KOR_20.KOR_19                20605885.705732
  KOR_20.KOR_20                12695384.221649
  KOR_20.KOR_21                2092242.166306
  KOR_20.KOR_22                1026250.983616
  KOR_20.KOR_23                505934.319309
  KOR_20.KOR_24                586439.990447
  KOR_20.KOR_25                3018385.524329
  KOR_20.KOR_26                1580340.404855
  KOR_20.KOR_27                1824144.66502
  KOR_20.KOR_28                575050.215106
  KOR_20.KOR_29                1318693.96896
  KOR_20.KOR_30                316883.358743
  KOR_20.KOR_31                822583.687654
  KOR_20.KOR_32                1726176.197837
  KOR_20.HH_KOR_Q1             1898119.964522
  KOR_20.HH_KOR_Q2             2918887.317706
  KOR_20.HH_KOR_Q3             4059653.730393
  KOR_20.HH_KOR_Q4             5330607.43237
  KOR_20.HH_KOR_Q5             8042072.700474
  KOR_20.IDT                   452756.935431
  KOR_20.INV                   91307
  KOR_20.EXT                   32710668
  KOR_21.KOR_00                381925.897271
  KOR_21.KOR_01                68515.099453
  KOR_21.KOR_02                363703.177658
  KOR_21.KOR_03                424774.885995
  KOR_21.KOR_04                386985.352081
  KOR_21.KOR_05                212200.992494
  KOR_21.KOR_06                1337518.326114
  KOR_21.KOR_07                284230.905119
  KOR_21.KOR_08                669299.335819
  KOR_21.KOR_09                771341.862511
  KOR_21.KOR_10                889929.024873
  KOR_21.KOR_11                405771.280948
  KOR_21.KOR_12                827454.651137
  KOR_21.KOR_13                723852.042525
  KOR_21.KOR_14                158346.975146
  KOR_21.KOR_15                1389485.921833
  KOR_21.KOR_16                205467.853946
  KOR_21.KOR_17                426017.996778
  KOR_21.KOR_18                746994.337441
  KOR_21.KOR_19                11856658.123794
  KOR_21.KOR_20                1422055.502041
  KOR_21.KOR_21                808946.98017
  KOR_21.KOR_22                1940733.467121
  KOR_21.KOR_23                3251101.149932
  KOR_21.KOR_24                1215039.743895
  KOR_21.KOR_25                7022014.168564
  KOR_21.KOR_26                2643463.508542
  KOR_21.KOR_27                2901703.947408
  KOR_21.KOR_28                2622576.021589
  KOR_21.KOR_29                4181819.916106
  KOR_21.KOR_30                1368901.558897
  KOR_21.KOR_31                3339690.906968
  KOR_21.KOR_32                3406.960228
  KOR_21.HH_KOR_Q1             6799852.685192
  KOR_21.HH_KOR_Q2             13875152.716174
  KOR_21.HH_KOR_Q3             18956603.103062
  KOR_21.HH_KOR_Q4             24644932.62883
  KOR_21.HH_KOR_Q5             33965923.992347
  KOR_21.EXT                   7089182
  KOR_22.KOR_00                231965.369702
  KOR_22.KOR_01                21133.022591
  KOR_22.KOR_02                304173.859792
  KOR_22.KOR_03                182474.483203
  KOR_22.KOR_04                301420.22212
  KOR_22.KOR_05                491653.557197
  KOR_22.KOR_06                797947.255695
  KOR_22.KOR_07                162259.741297
  KOR_22.KOR_08                478432.815887
  KOR_22.KOR_09                473234.974415
  KOR_22.KOR_10                1482309.502045
  KOR_22.KOR_11                360185.73102
  KOR_22.KOR_12                533601.174381
  KOR_22.KOR_13                529040.075948
  KOR_22.KOR_14                182032.343453
  KOR_22.KOR_15                391354.532052
  KOR_22.KOR_16                132584.991648
  KOR_22.KOR_17                390026.425731
  KOR_22.KOR_18                752909.336906
  KOR_22.KOR_19                10221319.581778
  KOR_22.KOR_20                1916287.396682
  KOR_22.KOR_21                1650300.623632
  KOR_22.KOR_22                20039223.579063
  KOR_22.KOR_23                8689180.857025
  KOR_22.KOR_24                923446.92392
  KOR_22.KOR_25                17443923.827016
  KOR_22.KOR_26                1916338.69977
  KOR_22.KOR_27                3932770.729988
  KOR_22.KOR_28                3361628.732192
  KOR_22.KOR_29                1550256.648479
  KOR_22.KOR_30                2168312.200586
  KOR_22.KOR_31                1306401.247359
  KOR_22.KOR_32                24936.900976
  KOR_22.HH_KOR_Q1             3424879.331599
  KOR_22.HH_KOR_Q2             6018745.620495
  KOR_22.HH_KOR_Q3             8336778.454266
  KOR_22.HH_KOR_Q4             11093711.346977
  KOR_22.HH_KOR_Q5             14619050.93192
  KOR_22.IDT                   31142015.951196
  KOR_22.INV                   27934
  KOR_22.EXT                   13281358
  KOR_23.KOR_00                978563.864928
  KOR_23.KOR_01                73503.179481
  KOR_23.KOR_02                1399333.478995
  KOR_23.KOR_03                979298.426942
  KOR_23.KOR_04                775504.976906
  KOR_23.KOR_05                361333.921531
  KOR_23.KOR_06                3324753.84395
  KOR_23.KOR_07                597628.11407
  KOR_23.KOR_08                1539139.660315
  KOR_23.KOR_09                1690988.648112
  KOR_23.KOR_10                2955885.874698
  KOR_23.KOR_11                1168339.433394
  KOR_23.KOR_12                2499857.810711
  KOR_23.KOR_13                2842334.465756
  KOR_23.KOR_14                417284.672509
  KOR_23.KOR_15                878587.397706
  KOR_23.KOR_16                1206009.729904
  KOR_23.KOR_17                559137.347635
  KOR_23.KOR_18                4479835.64171
  KOR_23.KOR_19                8614607.551681
  KOR_23.KOR_20                2551400.378372
  KOR_23.KOR_21                3065333.083173
  KOR_23.KOR_22                1702681.746977
  KOR_23.KOR_23                32304594.909524
  KOR_23.KOR_24                25802029.773576
  KOR_23.KOR_25                4864463.69632
  KOR_23.KOR_26                1232116.703099
  KOR_23.KOR_27                2406114.620682
  KOR_23.KOR_28                1467995.94844
  KOR_23.KOR_29                2996167.89191
  KOR_23.KOR_30                778213.212963
  KOR_23.KOR_31                2446299.96941
  KOR_23.HH_KOR_Q1             3492739.755337
  KOR_23.HH_KOR_Q2             7620431.395168
  KOR_23.HH_KOR_Q3             11989338.1975
  KOR_23.HH_KOR_Q4             17048099.375651
  KOR_23.HH_KOR_Q5             27492158.300966
  KOR_23.GOV_C                 125176.833827
  KOR_23.GOV_KOR               111450.166173
  KOR_23.EXT                   5566747
  KOR_24.KOR_00                49899.632594
  KOR_24.KOR_01                6053.520679
  KOR_24.KOR_02                267477.389443
  KOR_24.KOR_03                275313.939826
  KOR_24.KOR_04                168928.206108
  KOR_24.KOR_05                107634.612947
  KOR_24.KOR_06                427637.131353
  KOR_24.KOR_07                72903.782644
  KOR_24.KOR_08                329657.531965
  KOR_24.KOR_09                235550.297988
  KOR_24.KOR_10                311644.122895
  KOR_24.KOR_11                293193.205654
  KOR_24.KOR_12                156563.471726
  KOR_24.KOR_13                278012.105615
  KOR_24.KOR_14                134787.494236
  KOR_24.KOR_15                475072.028366
  KOR_24.KOR_16                101277.938582
  KOR_24.KOR_17                507450.071513
  KOR_24.KOR_18                620295.276148
  KOR_24.KOR_19                18692554.948706
  KOR_24.KOR_20                1445146.391043
  KOR_24.KOR_21                7903990.260989
  KOR_24.KOR_22                1874705.408582
  KOR_24.KOR_23                5036820.275919
  KOR_24.KOR_24                7267540.709506
  KOR_24.KOR_25                7137157.447318
  KOR_24.KOR_26                1854399.816858
  KOR_24.KOR_27                537604.526922
  KOR_24.KOR_28                2987059.612238
  KOR_24.KOR_29                3737550.282489
  KOR_24.KOR_30                605351.569137
  KOR_24.KOR_31                1529222.249673
  KOR_24.KOR_32                2547.661575
  KOR_24.HH_KOR_Q1             14399068.276923
  KOR_24.HH_KOR_Q2             21177672.514328
  KOR_24.HH_KOR_Q3             25880462.935869
  KOR_24.HH_KOR_Q4             33547306.292499
  KOR_24.HH_KOR_Q5             51119819.428116
  KOR_24.IDT                   50981735.631028
  KOR_24.EXT                   246837
  KOR_25.KOR_00                1163505.124591
  KOR_25.KOR_01                181329.255074
  KOR_25.KOR_02                5288757.437848
  KOR_25.KOR_03                1368264.142315
  KOR_25.KOR_04                1101570.21453
  KOR_25.KOR_05                2406720.777987
  KOR_25.KOR_06                11956277.92783
  KOR_25.KOR_07                1585644.380806
  KOR_25.KOR_08                4718311.764569
  KOR_25.KOR_09                2786837.755469
  KOR_25.KOR_10                6934264.857963
  KOR_25.KOR_11                3869895.024513
  KOR_25.KOR_12                4048225.984425
  KOR_25.KOR_13                6099786.776464
  KOR_25.KOR_14                921491.632875
  KOR_25.KOR_15                2068299.317407
  KOR_25.KOR_16                1887983.272589
  KOR_25.KOR_17                1686308.341334
  KOR_25.KOR_18                21623650.963515
  KOR_25.KOR_19                16632873.799812
  KOR_25.KOR_20                4731143.312267
  KOR_25.KOR_21                2639419.488768
  KOR_25.KOR_22                8515671.931194
  KOR_25.KOR_23                4490763.707866
  KOR_25.KOR_24                2303622.295794
  KOR_25.KOR_25                14273413.529389
  KOR_25.KOR_26                3751364.416637
  KOR_25.KOR_27                2691888.84876
  KOR_25.KOR_28                2927634.995629
  KOR_25.KOR_29                1316912.215265
  KOR_25.KOR_30                967941.301917
  KOR_25.KOR_31                1626007.578002
  KOR_25.KOR_32                4800.995518
  KOR_25.HH_KOR_Q1             467889.799425
  KOR_25.HH_KOR_Q2             672430.526332
  KOR_25.HH_KOR_Q3             836806.556354
  KOR_25.HH_KOR_Q4             1150244.961714
  KOR_25.HH_KOR_Q5             1806496.293327
  KOR_25.IDT                   88450450.493923
  KOR_25.EXT                   18939477
  KOR_26.KOR_00                199782.349788
  KOR_26.KOR_01                198662.160113
  KOR_26.KOR_02                534797.699929
  KOR_26.KOR_03                441253.249589
  KOR_26.KOR_04                509773.475805
  KOR_26.KOR_05                606940.32655
  KOR_26.KOR_06                1435656.885985
  KOR_26.KOR_07                312715.520375
  KOR_26.KOR_08                1761521.446958
  KOR_26.KOR_09                1042420.123936
  KOR_26.KOR_10                2198285.372407
  KOR_26.KOR_11                667562.755945
  KOR_26.KOR_12                563284.501571
  KOR_26.KOR_13                3238634.732363
  KOR_26.KOR_14                163973.380404
  KOR_26.KOR_15                2544631.85575
  KOR_26.KOR_16                1214490.92001
  KOR_26.KOR_17                837083.555296
  KOR_26.KOR_18                7940811.703119
  KOR_26.KOR_19                8825604.916663
  KOR_26.KOR_20                6213443.245643
  KOR_26.KOR_21                1223427.694219
  KOR_26.KOR_22                6121910.845157
  KOR_26.KOR_23                7786413.993963
  KOR_26.KOR_24                9904291.528859
  KOR_26.KOR_25                10400166.703124
  KOR_26.KOR_26                6986185.426136
  KOR_26.KOR_27                4946231.633188
  KOR_26.KOR_28                2818803.238201
  KOR_26.KOR_29                2975045.932558
  KOR_26.KOR_30                2395351.35359
  KOR_26.KOR_31                708241.538726
  KOR_26.KOR_32                4094.073712
  KOR_26.HH_KOR_Q1             668491.242364
  KOR_26.HH_KOR_Q2             868039.791512
  KOR_26.HH_KOR_Q3             1028408.826737
  KOR_26.HH_KOR_Q4             1334210.307221
  KOR_26.HH_KOR_Q5             1974490.69253
  KOR_26.EXT                   10376791
  KOR_27.KOR_20                128011.282378
  KOR_27.KOR_32                2658653.073962
  KOR_27.HH_KOR_Q1             326069.171126
  KOR_27.HH_KOR_Q2             468612.191655
  KOR_27.HH_KOR_Q3             583164.712201
  KOR_27.HH_KOR_Q4             801597.773064
  KOR_27.HH_KOR_Q5             1258934.795613
  KOR_27.GOV_C                 85704140.352424
  KOR_27.GOV_KOR               76305977.647576
  KOR_27.EXT                   20823
  KOR_28.KOR_00                2639.831717
  KOR_28.KOR_01                670.119251
  KOR_28.KOR_02                24153.580887
  KOR_28.KOR_03                7022.590022
  KOR_28.KOR_04                15077.813523
  KOR_28.KOR_05                21676.887356
  KOR_28.KOR_06                92014.679886
  KOR_28.KOR_07                16063.800474
  KOR_28.KOR_08                62290.66749
  KOR_28.KOR_09                67885.122606
  KOR_28.KOR_10                49944.536682
  KOR_28.KOR_11                48565.067557
  KOR_28.KOR_12                60841.254674
  KOR_28.KOR_13                39225.91018
  KOR_28.KOR_14                2814.487486
  KOR_28.KOR_15                127009.10845
  KOR_28.KOR_16                15881.972041
  KOR_28.KOR_17                14068.163887
  KOR_28.KOR_18                46542.058047
  KOR_28.KOR_19                609920.042035
  KOR_28.KOR_20                47775.569826
  KOR_28.KOR_21                47166.936235
  KOR_28.KOR_22                85919.18772
  KOR_28.KOR_23                250436.67407
  KOR_28.KOR_24                79541.154101
  KOR_28.KOR_25                253040.972785
  KOR_28.KOR_26                43888.164809
  KOR_28.KOR_27                3360.746662
  KOR_28.KOR_28                49458.109281
  KOR_28.KOR_29                17222.331459
  KOR_28.KOR_30                12872.702031
  KOR_28.KOR_31                58138.336969
  KOR_28.KOR_32                410.557048
  KOR_28.HH_KOR_Q1             2040306.778955
  KOR_28.HH_KOR_Q2             3822750.137101
  KOR_28.HH_KOR_Q3             7472289.791589
  KOR_28.HH_KOR_Q4             13878128.72657
  KOR_28.HH_KOR_Q5             24525588.428535
  KOR_28.GOV_C                 38140478.83768
  KOR_28.GOV_KOR               33958062.16232
  KOR_28.EXT                   192290
  KOR_29.KOR_00                94362.60456
  KOR_29.KOR_01                9274.527922
  KOR_29.KOR_02                82259.067904
  KOR_29.KOR_03                48672.378577
  KOR_29.KOR_04                56443.762749
  KOR_29.KOR_05                29433.620349
  KOR_29.KOR_06                193537.416338
  KOR_29.KOR_07                39550.741943
  KOR_29.KOR_08                106898.123567
  KOR_29.KOR_09                144880.745538
  KOR_29.KOR_10                136146.854956
  KOR_29.KOR_11                94378.750513
  KOR_29.KOR_12                165535.4293
  KOR_29.KOR_13                203925.120549
  KOR_29.KOR_14                26486.613507
  KOR_29.KOR_15                133994.638151
  KOR_29.KOR_16                41187.712164
  KOR_29.KOR_17                95935.056935
  KOR_29.KOR_18                318404.995188
  KOR_29.KOR_19                1218620.597537
  KOR_29.KOR_20                159898.956408
  KOR_29.KOR_21                332653.171118
  KOR_29.KOR_22                217333.056086
  KOR_29.KOR_23                414672.397669
  KOR_29.KOR_24                128622.671168
  KOR_29.KOR_25                524214.747661
  KOR_29.KOR_26                181581.645196
  KOR_29.KOR_27                74604.24902
  KOR_29.KOR_28                248648.026087
  KOR_29.KOR_29                538602.883491
  KOR_29.KOR_30                165532.570562
  KOR_29.KOR_31                131572.250574
  KOR_29.KOR_32                686.470106
  KOR_29.HH_KOR_Q1             8149942.056971
  KOR_29.HH_KOR_Q2             9840182.552285
  KOR_29.HH_KOR_Q3             11389612.405083
  KOR_29.HH_KOR_Q4             13682804.029484
  KOR_29.HH_KOR_Q5             19324471.102782
  KOR_29.GOV_C                 58645144.303573
  KOR_29.GOV_KOR               52214222.696427
  KOR_29.EXT                   193345
  KOR_30.KOR_00                68877.721488
  KOR_30.KOR_01                22581.064438
  KOR_30.KOR_02                73971.820785
  KOR_30.KOR_03                74994.816131
  KOR_30.KOR_04                68772.08662
  KOR_30.KOR_05                55208.117181
  KOR_30.KOR_06                246990.008945
  KOR_30.KOR_07                49809.990215
  KOR_30.KOR_08                203890.697283
  KOR_30.KOR_09                170569.396848
  KOR_30.KOR_10                94123.348487
  KOR_30.KOR_11                85636.243789
  KOR_30.KOR_12                144681.632948
  KOR_30.KOR_13                76490.852575
  KOR_30.KOR_14                23705.561025
  KOR_30.KOR_15                147759.73189
  KOR_30.KOR_16                30787.609416
  KOR_30.KOR_17                77978.971163
  KOR_30.KOR_18                181929.769523
  KOR_30.KOR_19                311456.12294
  KOR_30.KOR_20                482895.707662
  KOR_30.KOR_21                78325.305778
  KOR_30.KOR_22                1492105.541145
  KOR_30.KOR_23                511180.106666
  KOR_30.KOR_24                155026.243611
  KOR_30.KOR_25                1350577.243917
  KOR_30.KOR_26                312249.051006
  KOR_30.KOR_27                166763.872102
  KOR_30.KOR_28                889399.023327
  KOR_30.KOR_29                285598.267954
  KOR_30.KOR_30                1328058.002081
  KOR_30.KOR_31                284731.800346
  KOR_30.KOR_32                1124.700593
  KOR_30.HH_KOR_Q1             2305172.944245
  KOR_30.HH_KOR_Q2             3452697.30175
  KOR_30.HH_KOR_Q3             5075960.395522
  KOR_30.HH_KOR_Q4             7016189.21246
  KOR_30.HH_KOR_Q5             10748828.910793
  KOR_30.GOV_C                 1481873.286765
  KOR_30.GOV_KOR               1319373.713235
  KOR_30.IDT                   575386.805351
  KOR_30.EXT                   1009758
  KOR_31.KOR_00                102344.633013
  KOR_31.KOR_01                21493.114653
  KOR_31.KOR_02                190928.420332
  KOR_31.KOR_03                88176.539092
  KOR_31.KOR_04                86601.53676
  KOR_31.KOR_05                145013.535615
  KOR_31.KOR_06                307023.643231
  KOR_31.KOR_07                122469.007813
  KOR_31.KOR_08                311819.940138
  KOR_31.KOR_09                281171.59789
  KOR_31.KOR_10                374220.514701
  KOR_31.KOR_11                216841.140337
  KOR_31.KOR_12                288312.893026
  KOR_31.KOR_13                234145.843844
  KOR_31.KOR_14                29831.970097
  KOR_31.KOR_15                370240.754223
  KOR_31.KOR_16                58930.168714
  KOR_31.KOR_17                263166.320959
  KOR_31.KOR_18                478949.404899
  KOR_31.KOR_19                2903454.640709
  KOR_31.KOR_20                3142806.592097
  KOR_31.KOR_21                374468.6771
  KOR_31.KOR_22                505389.176163
  KOR_31.KOR_23                902924.87129
  KOR_31.KOR_24                243207.011797
  KOR_31.KOR_25                1738266.280897
  KOR_31.KOR_26                969476.422492
  KOR_31.KOR_27                318990.468291
  KOR_31.KOR_28                1041081.327066
  KOR_31.KOR_29                393420.758692
  KOR_31.KOR_30                397262.998175
  KOR_31.KOR_31                481385.834877
  KOR_31.KOR_32                587.850672
  KOR_31.HH_KOR_Q1             5393362.300684
  KOR_31.HH_KOR_Q2             7236366.202695
  KOR_31.HH_KOR_Q3             8923847.083408
  KOR_31.HH_KOR_Q4             11587995.472068
  KOR_31.HH_KOR_Q5             17400657.051486
  KOR_31.EXT                   781297
  KOR_32.KOR_00                326563.132635
  KOR_32.KOR_01                13747.852695
  KOR_32.KOR_02                70910.874967
  KOR_32.KOR_03                17523.033183
  KOR_32.KOR_04                74897.304697
  KOR_32.KOR_05                160078.940388
  KOR_32.KOR_06                694677.280549
  KOR_32.KOR_07                24916.129508
  KOR_32.KOR_08                45136.212237
  KOR_32.KOR_09                119677.53446
  KOR_32.KOR_10                62535.181044
  KOR_32.KOR_11                51051.443044
  KOR_32.KOR_12                73647.185134
  KOR_32.KOR_13                19677.79085
  KOR_32.KOR_14                18218.276539
  KOR_32.KOR_15                306051.351542
  KOR_32.KOR_16                163045.527927
  KOR_32.KOR_17                38858.730504
  KOR_32.KOR_18                31763.151703
  KOR_32.KOR_19                516897.560745
  KOR_32.KOR_20                70900.204152
  KOR_32.KOR_21                202387.424378
  KOR_32.KOR_22                274104.182632
  KOR_32.KOR_23                58350.808917
  KOR_32.KOR_24                308966.979997
  KOR_32.KOR_25                205644.518233
  KOR_32.KOR_26                139408.12918
  KOR_32.KOR_27                50126.324192
  KOR_32.KOR_28                31198.664858
  KOR_32.KOR_29                413009.057471
  KOR_32.KOR_30                72965.14021
  KOR_32.KOR_31                48254.06101
  KOR_32.KOR_32                99113.010417
  LAB.KOR_00                   6027450
  LAB.KOR_01                   665949
  LAB.KOR_02                   12718635
  LAB.KOR_03                   6658514
  LAB.KOR_04                   6765399
  LAB.KOR_05                   1386293
  LAB.KOR_06                   27706692
  LAB.KOR_07                   5319045
  LAB.KOR_08                   9931088
  LAB.KOR_09                   18216751
  LAB.KOR_10                   34881414
  LAB.KOR_11                   14834875
  LAB.KOR_12                   23211838
  LAB.KOR_13                   21970308
  LAB.KOR_14                   4079120
  LAB.KOR_15                   22337715
  LAB.KOR_16                   6517436
  LAB.KOR_17                   8021060
  LAB.KOR_18                   88059844
  LAB.KOR_19                   97459030
  LAB.KOR_20                   35026423
  LAB.KOR_21                   29557456
  LAB.KOR_22                   36152166
  LAB.KOR_23                   44752740
  LAB.KOR_24                   20776346
  LAB.KOR_25                   94102706
  LAB.KOR_26                   46070383
  LAB.KOR_27                   79178454
  LAB.KOR_28                   76439854
  LAB.KOR_29                   76533125
  LAB.KOR_30                   11714058
  LAB.KOR_31                   18525618
  LAB.EXT                      915000
  CAP.KOR_00                   21366389.239344
  CAP.KOR_01                   634198.263287
  CAP.KOR_02                   5942474.328427
  CAP.KOR_03                   2901143.747351
  CAP.KOR_04                   5025274.900184
  CAP.KOR_05                   119959.415
  CAP.KOR_06                   29001971.97161
  CAP.KOR_07                   2580103.218342
  CAP.KOR_08                   6348096.661305
  CAP.KOR_09                   10425940.297695
  CAP.KOR_10                   20533975.608585
  CAP.KOR_11                   3338868.954422
  CAP.KOR_12                   10669203.607978
  CAP.KOR_13                   513256
  CAP.KOR_14                   2002519.334392
  CAP.KOR_15                   7642362.618376
  CAP.KOR_16                   7661389.414118
  CAP.KOR_17                   4604896.972569
  CAP.KOR_18                   14196850.971279
  CAP.KOR_19                   61668594.485245
  CAP.KOR_20                   4769637.072186
  CAP.KOR_21                   7932170.863481
  CAP.KOR_22                   24071476.47608
  CAP.KOR_23                   51326299.875122
  CAP.KOR_24                   81406534.982655
  CAP.KOR_25                   23291498.960587
  CAP.KOR_26                   20131980.967286
  CAP.KOR_27                   168573.236
  CAP.KOR_28                   2722024.605668
  CAP.KOR_29                   17786767.111726
  CAP.KOR_30                   2439403.149342
  CAP.KOR_31                   5184602.384356
  CAP.KOR_32                   4804.306
  FIRM_KOR.CAP                 352707156.91311
  FIRM_KOR.HH_KOR_Q1           4573798.056749
  FIRM_KOR.HH_KOR_Q2           13345262.328067
  FIRM_KOR.HH_KOR_Q3           22532654.024549
  FIRM_KOR.HH_KOR_Q4           34999474.066248
  FIRM_KOR.HH_KOR_Q5           65877586.730902
  FIRM_KOR.GOV_C               27322834.623569
  FIRM_KOR.GOV_KOR             328807.591496
  FIRM_KOR.EXT                 20976017.701017
  HH_KOR_Q1.LAB                10929551.445377
  HH_KOR_Q1.CAP                2411234.856781
  HH_KOR_Q1.FIRM_KOR           21195345.416516
  HH_KOR_Q1.GOV_C              26871826.231317
  HH_KOR_Q1.GOV_KOR            5568177.347597
  HH_KOR_Q1.EXT                2182286.30953
  HH_KOR_Q2.LAB                66449666.379666
  HH_KOR_Q2.CAP                8535053.336909
  HH_KOR_Q2.FIRM_KOR           34527135.640831
  HH_KOR_Q2.GOV_C              37105077.818267
  HH_KOR_Q2.GOV_KOR            7688634.632048
  HH_KOR_Q2.EXT                3704223.104547
  HH_KOR_Q3.LAB                146713084.012517
  HH_KOR_Q3.CAP                15921394.743501
  HH_KOR_Q3.FIRM_KOR           42973607.835967
  HH_KOR_Q3.GOV_C              40084222.542909
  HH_KOR_Q3.GOV_KOR            8305950.553496
  HH_KOR_Q3.EXT                4587365.491227
  HH_KOR_Q4.LAB                260565664.889051
  HH_KOR_Q4.CAP                22759373.458262
  HH_KOR_Q4.FIRM_KOR           51451513.159141
  HH_KOR_Q4.GOV_C              40363416.533871
  HH_KOR_Q4.GOV_KOR            8363803.028526
  HH_KOR_Q4.EXT                5741953.444984
  HH_KOR_Q5.LAB                500159218.273389
  HH_KOR_Q5.CAP                55019930.820816
  HH_KOR_Q5.FIRM_KOR           119824944.203957
  HH_KOR_Q5.GOV_C              49419646.21493
  HH_KOR_Q5.GOV_KOR            10240366.702712
  HH_KOR_Q5.EXT                16299803.787626
  GOV_C.KOR_00                 -7780.953806
  GOV_C.KOR_01                 -13187.383634
  GOV_C.KOR_02                 8103559.993292
  GOV_C.KOR_03                 1696525.263304
  GOV_C.KOR_04                 815290.064042
  GOV_C.KOR_05                 10863790.08733
  GOV_C.KOR_06                 4552836.406099
  GOV_C.KOR_07                 531633.640347
  GOV_C.KOR_08                 2441199.20354
  GOV_C.KOR_09                 915395.116871
  GOV_C.KOR_10                 5027744.107372
  GOV_C.KOR_11                 1715010.015765
  GOV_C.KOR_12                 1678430.739935
  GOV_C.KOR_13                 5324069.107411
  GOV_C.KOR_14                 666060.11176
  GOV_C.KOR_15                 373302.608995
  GOV_C.KOR_16                 2751429.609362
  GOV_C.KOR_17                 101172.833513
  GOV_C.KOR_18                 10078830.690841
  GOV_C.KOR_19                 9259077.657866
  GOV_C.KOR_20                 -1093603.200099
  GOV_C.KOR_21                 5504641.873434
  GOV_C.KOR_22                 3618466.708529
  GOV_C.KOR_23                 6798588.953219
  GOV_C.KOR_24                 22235030.305495
  GOV_C.KOR_25                 1962582.567052
  GOV_C.KOR_26                 1797176.655414
  GOV_C.KOR_27                 29680.704462
  GOV_C.KOR_28                 177058.759416
  GOV_C.KOR_29                 661664.485698
  GOV_C.KOR_30                 2214136.505461
  GOV_C.KOR_31                 1639843.361772
  GOV_C.KOR_32                 -4656.600059
  GOV_C.CAP                    974091.854565
  GOV_C.FIRM_KOR               90704568.055107
  GOV_C.HH_KOR_Q1              6293628.810474
  GOV_C.HH_KOR_Q2              20857383.160932
  GOV_C.HH_KOR_Q3              39340204.955991
  GOV_C.HH_KOR_Q4              68512156.88334
  GOV_C.HH_KOR_Q5              175694020.353566
  GOV_C.EXT                    4591073.685024
  GOV_KOR.KOR_00               -241541.282832
  GOV_KOR.KOR_01               -15564.954079
  GOV_KOR.KOR_02               6310147.765809
  GOV_KOR.KOR_03               813615.906083
  GOV_KOR.KOR_04               467536.717693
  GOV_KOR.KOR_05               10485707.076428
  GOV_KOR.KOR_06               1495018.942
  GOV_KOR.KOR_07               303791.313092
  GOV_KOR.KOR_08               336205.99052
  GOV_KOR.KOR_09               479499.93739
  GOV_KOR.KOR_10               1110316.989052
  GOV_KOR.KOR_11               642550.066057
  GOV_KOR.KOR_12               636639.288609
  GOV_KOR.KOR_13               3618269.08703
  GOV_KOR.KOR_14               449805.783357
  GOV_KOR.KOR_15               196219.264364
  GOV_KOR.KOR_16               1108580.663227
  GOV_KOR.KOR_17               35770.82842
  GOV_KOR.KOR_18               8314086.789682
  GOV_KOR.KOR_19               7281659.345391
  GOV_KOR.KOR_20               -1886143.809294
  GOV_KOR.KOR_21               4403798.548177
  GOV_KOR.KOR_22               2478590.203825
  GOV_KOR.KOR_23               5373867.383594
  GOV_KOR.KOR_24               18781356.471777
  GOV_KOR.KOR_25               1182950.956073
  GOV_KOR.KOR_26               1294133.127229
  GOV_KOR.KOR_27               1528.022647
  GOV_KOR.KOR_28               63511.033396
  GOV_KOR.KOR_29               15477.811586
  GOV_KOR.KOR_30               1869218.593518
  GOV_KOR.KOR_31               1298896.140182
  GOV_KOR.CAP                  85008.016055
  GOV_KOR.FIRM_KOR             10627589.587011
  GOV_KOR.HH_KOR_Q1            335789.371392
  GOV_KOR.HH_KOR_Q2            1112821.837989
  GOV_KOR.HH_KOR_Q3            2098951.668491
  GOV_KOR.HH_KOR_Q4            3655387.819232
  GOV_KOR.HH_KOR_Q5            9373953.632869
  GOV_KOR.GOV_C                110330998.822376
  GOV_KOR.EXT                  306165.196847
  IDT.KOR_00                   5473063
  IDT.KOR_01                   395710
  IDT.KOR_02                   5353878
  IDT.KOR_03                   2214616
  IDT.KOR_04                   1339137
  IDT.KOR_05                   3106579
  IDT.KOR_06                   22183307
  IDT.KOR_07                   3818092
  IDT.KOR_08                   9545523
  IDT.KOR_09                   4203039
  IDT.KOR_10                   55369103
  IDT.KOR_11                   12096313
  IDT.KOR_12                   9148860
  IDT.KOR_13                   19315455
  IDT.KOR_14                   727198
  IDT.KOR_15                   6792479
  IDT.KOR_16                   16546204
  IDT.KOR_17                   4071808
  IDT.KOR_18                   5289743
  IDT.KOR_19                   13334189
  IDT.KOR_20                   26926605
  IDT.KOR_21                   3941265
  IDT.KOR_22                   27985861
  IDT.KOR_23                   10304822
  IDT.KOR_24                   53154142
  IDT.KOR_25                   20879999
  IDT.KOR_26                   5377488
  IDT.KOR_27                   46736046
  IDT.KOR_28                   8938740
  IDT.KOR_29                   10552946
  IDT.KOR_30                   4751417
  IDT.KOR_31                   3461403
  IDT.FIRM_KOR                 147304037.307651
  IDT.HH_KOR_Q1                -28405490.402609
  IDT.HH_KOR_Q2                -11082714.736553
  IDT.HH_KOR_Q3                14373005.671746
  IDT.HH_KOR_Q4                42268228.502115
  IDT.HH_KOR_Q5                141425199.841515
  IDT.GOV_C                    -2060783.463065
  IDT.GOV_KOR                  11422900
  IDT.EXT                      -89650619.720802
  INV.IDT                      6843082
  EXT.KOR_00                   2014845.997293
  EXT.KOR_01                   26854.074426
  EXT.KOR_02                   17394527.912472
  EXT.KOR_03                   15603966.083262
  EXT.KOR_04                   5034784.318081
  EXT.KOR_05                   49101858.421242
  EXT.KOR_06                   54859264.68029
  EXT.KOR_07                   3432898.828219
  EXT.KOR_08                   42205727.144635
  EXT.KOR_09                   5944756.648043
  EXT.KOR_10                   75595801.29499
  EXT.KOR_11                   20058660.963756
  EXT.KOR_12                   18190976.363478
  EXT.KOR_13                   24770619.80556
  EXT.KOR_14                   2836376.77049
  EXT.KOR_15                   1837781.508265
  EXT.KOR_16                   29863906.313294
  EXT.KOR_17                   486548.365498
  EXT.KOR_18                   9259905.548197
  EXT.KOR_19                   8772824.511499
  EXT.KOR_20                   21695046.937207
  EXT.KOR_21                   8334591.714908
  EXT.KOR_22                   12296063.611567
  EXT.KOR_23                   4727122.788065
  EXT.KOR_24                   1113631.240072
  EXT.KOR_25                   8865336.516288
  EXT.KOR_26                   3196089.25007
  EXT.KOR_27                   4132508.036891
  EXT.KOR_28                   1769704.60152
  EXT.KOR_29                   10549837.59099
  EXT.KOR_30                   1114503.75168
  EXT.KOR_31                   2318268.11369
  EXT.KOR_32                   3106.294059
  EXT.LAB                      1695600
  EXT.FIRM_KOR                 24054850.829527
  EXT.HH_KOR_Q1                8492131.503082
  EXT.HH_KOR_Q2                13917322.059299
  EXT.HH_KOR_Q3                19577309.256027
  EXT.HH_KOR_Q4                26522849.544283
  EXT.HH_KOR_Q5                40550951.276569
  EXT.GOV_C                    5012096.898904
  EXT.GOV_KOR                  60133.632309
  EXT.IDT                      78977892
  EXT.INV                      -281399
  EXT.EXT                      1238870
/;
$onlisting

* Calibration begins. All quantities equal benchmark values at unit prices.
parameters
 mat0(ac,ac2) "Trillion won", gap(ac), q0(i), y0(n), io(i,j), lab0(i), cap0(i),
 al(i), ak(i), vash(i), kl(i), imp(i), tax(n,i), depr(i), es(i), ds(i),
 phl(ac), phk(ac), shares(n,m), xpay(n), sav(n), cb(h), beta(i,h),
 gc(i,gov), gv(i), stock(i), i0(i), iw(i), tohh(n), paygov(n);
scalars samGap, ltot, ktot, iTot, sf0, fL, fK, exCap, exStock;
mat0(ac,ac2)=raw(ac,ac2)/1e6;
gap(ac)=sum(ac2,mat0(ac,ac2)-mat0(ac2,ac));
samGap=smax(ac,abs(gap(ac)));
abort$(card(ac)<>46 or card(i)<>33 or card(n)<>8 or sum((ac,ac2)$(raw(ac,ac2)<>0),1)<>1540
    or samGap>1e-10) "Unexpected SAM size or imbalance in trillion won",samGap;
q0(i)=sum(ac,mat0(i,ac));
y0(n)=sum(ac,mat0(n,ac));
lab0(i)=mat0('LAB',i); cap0(i)=mat0('CAP',i);
abort$(smin(i,min(q0(i),lab0(i)+cap0(i)))<=0 or smin(n,y0(n))<=0) "Invalid base";
ltot=sum(i,lab0(i)); ktot=sum(i,cap0(i));
al(i)=lab0(i)/q0(i); ak(i)=cap0(i)/q0(i);
vash(i)=al(i)+ak(i); kl(i)=ak(i)/vash(i);
io(i,j)=mat0(i,j)/q0(j);
imp(i)=mat0('EXT',i)/q0(i);
depr(i)=mat0('IDT',i)/q0(i);
tax(gov,i)=mat0(gov,i)/q0(i);
es(i)=mat0(i,'EXT')/q0(i); ds(i)=1-es(i);
abort$(smin(i,ds(i))<=0 or smin(i,es(i))<0) "Invalid domestic/export mix";
phl(ac)=mat0(ac,'LAB')/sum(ac2,mat0(ac2,'LAB'));
phk(ac)=mat0(ac,'CAP')/sum(ac2,mat0(ac2,'CAP'));
fL=mat0('LAB','EXT'); fK=mat0('CAP','EXT');
shares(n,m)=mat0(n,m)/y0(m);
xpay(n)=mat0('EXT',n)/y0(n);
sav(n)=mat0('IDT',n)/y0(n);
* Public saving is residual. sav(gov) is its coefficient on public receipts.
sav(gov)=1-sum(n,shares(n,gov))-xpay(gov);
cb(h)=sum(i,mat0(i,h))/y0(h);
beta(i,h)=mat0(i,h)/(cb(h)*y0(h));
gc(i,gov)=mat0(i,gov); gv(i)=sum(gov,gc(i,gov));
i0(i)=mat0(i,'IDT'); iTot=sum(i,i0(i)); iw(i)=i0(i)/iTot;
stock(i)=mat0(i,'INV');
exCap=mat0('EXT','IDT'); exStock=mat0('EXT','INV');
sf0=mat0('IDT','EXT');
tohh('HH_KOR_Q1')=1; paygov('GOV_C')=1;

* 2. Simultaneous model. Single-source CES indices collapse to domestic
*    prices. Imported inputs use fixed coefficients. CES sigma=0.8, CET psi=2.
*    Holding household saving fixed transfers the difference to consumption.
*    The foreign account values trade at the current exchange rate. Other
*    cross-border flows stay in the original SAM units.
scalars tr "Current transfer", freeze "1 holds household net saving constant",
        fixsf "1 holds foreign saving fixed", maxeq /0/, maxomit /0/,
        cnsGap, omittedGap, maxacct /0/, nsolves /0/;
positive variables pd(i), wk, er, q(i), y(n), va(i), px(i), yl, yk, budget(h), realI;
variables sn(n), foreign;
equations valueIdx(i), revenue(i), zeroProfit(i), laborIncome, capitalIncome,
    laborMarket, capitalMarket, incomes(n), hhBudget(h), hhSave(h), firmSave,
    govSave(gov), foreignAcct, extClosure, investment, goods(i);

* va is the VA price index. These calibrated share forms
* also handle zero benchmark labor and zero exports without negative powers.
$macro LUSE(j) (al(j)*va(j)**0.8*q(j))
$macro KUSE(j) (ak(j)*va(j)**0.8*q(j)/(wk**0.8))
$macro EXPORTQ(j) (es(j)*sqr(er/px(j))*q(j))
$macro SALES(j) (ds(j)*sqr(pd(j)/px(j))*q(j))
valueIdx(i).. va(i) =e= power(1-kl(i)+kl(i)*wk**0.2,5);
revenue(i).. px(i) =e= (ds(i)*power(pd(i),3)+es(i)*power(er,3))**(1/3);
zeroProfit(i).. px(i) =e= sum(j,io(j,i)*pd(j))+vash(i)*va(i)
                       + imp(i)*er + sum(gov,tax(gov,i)) + depr(i);
laborIncome.. yl =e= sum(i,LUSE(i))+fL;
capitalIncome.. yk =e= wk*sum(i,KUSE(i))+fK;
laborMarket.. sum(i,LUSE(i)) =e= ltot;
capitalMarket.. sum(i,KUSE(i)) =e= ktot;
incomes(n).. y(n) =e= sum(m,shares(n,m)*y(m))+phl(n)*yl+phk(n)*yk
                     +mat0(n,'EXT')+sum(i,tax(n,i)*q(i))+tohh(n)*tr;
hhBudget(h).. budget(h) =e= cb(h)*y(h)+freeze*sav(h)*(y(h)-y0(h));
hhSave(h).. sn(h) =e= sav(h)*(y(h)-freeze*(y(h)-y0(h)));
firmSave.. sn('FIRM_KOR') =e= sav('FIRM_KOR')*y('FIRM_KOR');
govSave(gov).. sn(gov) =e= sav(gov)*y(gov)-sum(i,gc(i,gov)*pd(i))-paygov(gov)*tr;
foreignAcct.. foreign =e= er*sum(i,imp(i)*q(i)-EXPORTQ(i))
                     +sum(n,xpay(n)*y(n)-mat0(n,'EXT'))
                     +phl('EXT')*yl+phk('EXT')*yk+exCap+exStock-fL-fK;
extClosure.. (1-fixsf)*(er-1)+fixsf*(foreign-sf0) =e= 0;
investment.. realI*sum(i,iw(i)*pd(i)) =e= sum(i,depr(i)*q(i))+sum(n,sn(n))
                   +foreign-exCap-exStock-sum(i,stock(i)*pd(i));
goods(i)$(not sameas(i,'KOR_32')).. SALES(i) =e= sum(j,io(i,j)*q(j))
                   +sum(h,beta(i,h)*budget(h))/pd(i)+gv(i)+stock(i)+iw(i)*realI;
model korea /valueIdx,revenue,zeroProfit,laborIncome,capitalIncome,laborMarket,capitalMarket,
             incomes,hhBudget,hhSave,firmSave,govSave,foreignAcct,extClosure,investment,goods/;
korea.holdfixed=1;
* Create a numbered solver file only if absent. Leave conopt.opt untouched.
* Lower feasibility tolerances limit drift in the omitted goods market.
$ifthen not exist conopt.983
$onEcho > conopt.983
Tol_Feas_Max 1e-10
Tol_Feas_Min 1e-12
Tol_Feas_Tria 1e-12
$offEcho
$endif
korea.optfile=983;
pd.lo(i)=1e-7; wk.lo=1e-7; er.lo=1e-7; va.lo(i)=1e-7; px.lo(i)=1e-7;

set run "Direct solve first, then four paths" /direct,grid/;
parameters indicators(stage,metric), fullP(i), fullQ(i), fullY(n),
   curve(s,t,*), endings(s), errGoods(i), errZP(i), errY(n), hhGap(h);
scalars fullW, fullInv, fullRes, fullWalras, fullMS, fullSS, firstI,
   transferStep, yLabor, yCapital, sfEval, imEval, eqAux;
file curves / '%prefix%_curve.csv' /;
curves.pw=500; curves.nd=12; curves.nz=1e-25;
put curves 'setting,step,transfer,investment,wk,e,sf,residual,omitted_market,modelstat,solvestat'/;
$ifthen %detail%==1
file sect / '%prefix%_sectors.csv' /;
sect.pw=400; sect.nz=1e-25;
put sect 'setting,step,industry,price,output'/;
$endif

* The direct policy solve uses the benchmark as its initial point. Each of
* the other runs starts over at zero transfer, then warm-starts each step.
loop((run,s)$(sameas(run,'grid') or sameas(s,'base_maintained')),
    fixsf=fs(s); freeze=blocked(s);
    pd.l(i)=1; wk.l=1; er.l=1; va.l(i)=1; px.l(i)=1;
    q.l(i)=q0(i); y.l(n)=y0(n); yl.l=ltot+fL; yk.l=ktot+fK;
    budget.l(h)=cb(h)*y0(h); sn.l(n)=mat0('IDT',n); foreign.l=sf0; realI.l=iTot;
    loop(t$(sameas(run,'grid') or ord(t)=card(t)),
        transferStep=ord(t)-1;
        tr=target*transferStep/(card(t)-1);
        solve korea using cns;
        nsolves=nsolves+1;
        abort$(korea.solvestat<>1 or (korea.modelstat<>16 and korea.modelstat<>15 and korea.modelstat<>17))
                 "CNS failed",run,s,t,korea.modelstat,korea.solvestat;
        abort$(min(wk.l,er.l,smin(i,min(pd.l(i),q.l(i),px.l(i),va.l(i))),
                   smin(h,budget.l(h)),smin(n,y.l(n)),realI.l)<=0) "Invalid economic domain",s,t;
* Re-evaluate equations including the omitted market at returned levels.
        yLabor=sum(i,al(i)*va.l(i)**0.8*q.l(i))+fL;
        yCapital=wk.l*sum(i,ak(i)*va.l(i)**0.8*q.l(i)/(wk.l**0.8))+fK;
        errGoods(i)=(ds(i)*sqr(pd.l(i)/px.l(i))*q.l(i)-sum(j,io(i,j)*q.l(j))
                    -sum(h,beta(i,h)*budget.l(h))/pd.l(i)-gv(i)-stock(i)-iw(i)*realI.l)/q0(i);
        errZP(i)=px.l(i)-sum(j,io(j,i)*pd.l(j))-vash(i)*va.l(i)
                    -imp(i)*er.l-sum(gov,tax(gov,i))-depr(i);
        errY(n)=(y.l(n)-sum(m,shares(n,m)*y.l(m))-phl(n)*yLabor-phk(n)*yCapital
                    -mat0(n,'EXT')-sum(i,tax(n,i)*q.l(i))-tohh(n)*tr)/y0(n);
        sfEval=er.l*sum(i,imp(i)*q.l(i)-es(i)*sqr(er.l/px.l(i))*q.l(i))
             +sum(n,xpay(n)*y.l(n)-mat0(n,'EXT'))+phl('EXT')*yLabor+phk('EXT')*yCapital
             +exCap+exStock-fL-fK;
        imEval=(sum(i,depr(i)*q.l(i))+sum(n,sn.l(n))+sfEval-exCap-exStock
                   -sum(i,stock(i)*pd.l(i)))/sum(i,iw(i)*pd.l(i));
        hhGap(h)=y.l(h)-budget.l(h)-sn.l(h)-sum(n,shares(n,h)*y.l(h))-xpay(h)*y.l(h);
        maxacct=max(maxacct,smax(h,abs(hhGap(h))));
        eqAux=max(smax(i,abs(va.l(i)-power(1-kl(i)+kl(i)*wk.l**0.2,5))),
                  smax(i,abs(power(px.l(i),3)-ds(i)*power(pd.l(i),3)-es(i)*power(er.l,3))),
                  abs(yl.l-yLabor)/ltot,abs(yk.l-yCapital)/ktot,
                  smax(h,abs(budget.l(h)-cb(h)*y.l(h)-freeze*sav(h)*(y.l(h)-y0(h)))/y0(h)),
                  smax(h,abs(sn.l(h)-sav(h)*(y.l(h)-freeze*(y.l(h)-y0(h))))/y0(h)),
                  abs(sn.l('FIRM_KOR')-sav('FIRM_KOR')*y.l('FIRM_KOR'))/y0('FIRM_KOR'),
                  smax(gov,abs(sn.l(gov)-sav(gov)*y.l(gov)+sum(i,gc(i,gov)*pd.l(i))
                              +paygov(gov)*tr)/y0(gov)));
        cnsGap=max(eqAux,smax(i,abs(errZP(i))),smax(i$(not sameas(i,'KOR_32')),abs(errGoods(i))),
                  smax(n,abs(errY(n))),abs(yLabor-fL-ltot)/ltot,abs((yCapital-fK)/wk.l-ktot)/ktot,
                  abs(realI.l-imEval)/iTot,abs(foreign.l-sfEval)/max(1,abs(sf0)),
                  (1-fixsf)*abs(er.l-1)+fixsf*abs(foreign.l-sf0)/max(1,abs(sf0)));
        omittedGap=abs(errGoods('KOR_32'));
        maxeq=max(maxeq,cnsGap); maxomit=max(maxomit,omittedGap);
        if(sameas(run,'direct'),
            fullP(i)=pd.l(i); fullQ(i)=q.l(i); fullY(n)=y.l(n);
            fullW=wk.l; fullInv=realI.l; fullRes=cnsGap; fullWalras=omittedGap;
            fullMS=korea.modelstat; fullSS=korea.solvestat;
            indicators('full','INV')=realI.l;
            indicators('full','SF')=foreign.l;
            indicators('full','EXP')=sum(i,es(i)*sqr(er.l/px.l(i))*q.l(i));
            indicators('full','WK_pct')=100*(wk.l-1);
            indicators('full',metric)$sum(h$cm(h,metric),1)=sum(h$cm(h,metric),
                            budget.l(h)/exp(sum(i,beta(i,h)*log(pd.l(i)))));
            indicators('full',metric)$sum(n$sm(n,metric),1)=sum(n$sm(n,metric),sn.l(n));
        else
            if(ord(t)=1,firstI=realI.l;);
            curve(s,t,'investment')=realI.l; curve(s,t,'wk')=wk.l;
            curve(s,t,'e')=er.l; curve(s,t,'sf')=foreign.l;
            curve(s,t,'residual')=cnsGap; curve(s,t,'omitted_market')=omittedGap;
            endings(s)=realI.l-firstI;
            put curves s.tl:0,',',transferStep:0:0,',',tr:0:12,',',realI.l:0:12,',',wk.l:0:12,',',
                er.l:0:12,',',foreign.l:0:12,',',cnsGap:0:17,',',omittedGap:0:17,',',
                korea.modelstat:0:0,',',korea.solvestat:0:0/;
$ifthen %detail%==1
            loop(i,put sect s.tl:0,',',transferStep:0:0,',',i.tl:0,',',pd.l(i):0:13,',',q.l(i):0:13/;);
$endif
        );
    );
);
putclose curves;
$ifthen %detail%==1
putclose sect;
$endif

* 3. Independent computation chain. No CNS solution values are used here.
*    At given WK, E=1, solve zero profits by inverting the CET price index.
*    Then recover 33 outputs and 8 incomes from a 41 by 41 linear system.
*    The omitted 'Other' row is replaced by labor clearing. In State A,
*    capital is allowed to be out of balance, and factor income is computed
*    from actual factor use. The capital return is then found by bisection.
sets useA(a), chain(stage) /benchmark,stateA,policy/;
parameters coef(a,b), rhs(a), work(a,b), soln(a), swaprow(b), fac(a),
    cp(i), nextP(i), uc(i), outP(i), dl(i), dk(i), costva(i), dc(i), ec(i),
    incMat(n,i), incConst(n), invQ(i), invY(n), sqty(i), sy(n), ss(n), bc(h),
    chainP(stage,i), chainQ(stage,i), chainY(stage,n), chainW(stage),
    residualK(stage), residualL(stage), priceRes(stage), coefCheck(stage),
    chainGoods(stage,i), chainYgap(stage,n), chResidual(stage);
scalars pivmax,pick,pivot,tmp,solveGap,maxLinGap /0/, loW,hiW,curW,
    lowGap,highGap,rad,attempt,wdone,prIter,pErr,kkGap,invC,pInv,
    cYL,cYK,cSF,cI,cEx,cLab,cKap,bracketed;
useA(a)=no; useA(i)=yes; useA(n)=yes; 
loW=1; hiW=1; lowGap=0; highGap=0;
invY(n)=sav(n)+xpay(n);
loop(stage$chain(stage),
    tr=target$(not sameas(stage,'benchmark'));
    wdone=0; attempt=0; bracketed=0; rad=0.01;
    while(wdone=0,
        attempt=attempt+1;
        abort$(attempt>90) "No capital-market root found within search limit",stage;
        curW=1;
        if(sameas(stage,'policy'),
            if(bracketed=0,
                if(mod(attempt,2)=1,curW=1-rad; else curW=1+rad;);
            else
                curW=(loW+hiW)/2;
            );
        );
        costva(i)=1-kl(i)+kl(i)*curW**0.2;
        dl(i)=al(i)*power(costva(i),4);
        dk(i)=ak(i)*power(costva(i),4)/curW**0.8;
        uc(i)=vash(i)*power(costva(i),5)+imp(i)+sum(gov,tax(gov,i))+depr(i);
        cp(i)=1; pErr=1; prIter=0;
        while(pErr>2e-15 and prIter<2000,
            prIter=prIter+1;
            nextP(i)=(power(uc(i)+sum(j,io(j,i)*cp(j)),3)-es(i))/ds(i);
            abort$(smin(i,nextP(i))<=0) "CET price inversion left its positive domain",curW;
            nextP(i)=nextP(i)**(1/3);
            pErr=smax(i,abs(nextP(i)-cp(i))); cp(i)=nextP(i);
        );
        abort$(pErr>1e-12) "Price iteration did not converge",pErr,curW;
        outP(i)=(ds(i)*power(cp(i),3)+es(i))**(1/3);
        dc(i)=ds(i)*sqr(cp(i)/outP(i)); ec(i)=es(i)/sqr(outP(i));
        pInv=sum(i,iw(i)*cp(i));
        incMat(n,i)=phl(n)*dl(i)+phk(n)*curW*dk(i)+tax(n,i);
        incConst(n)=phl(n)*fL+phk(n)*fK+mat0(n,'EXT')+tohh(n)*tr;
        invQ(i)=(depr(i)+imp(i)-ec(i)+phl('EXT')*dl(i)+phk('EXT')*curW*dk(i))/pInv;
        invC=(-tr-sum(i,(gv(i)+stock(i))*cp(i))+phl('EXT')*fL+phk('EXT')*fK
             -sum(n,mat0(n,'EXT'))-fL-fK)/pInv;
        coef(a,b)=0; rhs(a)=0;
        coef(i,j)=dc(i)*sameas(i,j)-io(i,j)-iw(i)*invQ(j);
        coef(i,n)=-iw(i)*invY(n)/pInv;
        coef(i,h)=coef(i,h)-beta(i,h)*cb(h)/cp(i);
        rhs(i)=gv(i)+stock(i)+iw(i)*invC;
        coef(n,i)=-incMat(n,i);
        coef(n,m)=1$sameas(n,m)-shares(n,m);
        rhs(n)=incConst(n);
        coef('KOR_32',b)=0; coef('KOR_32',i)=dl(i); rhs('KOR_32')=ltot;
* In-place Gauss-Jordan elimination with partial row pivoting. The inputs
* are coef, rhs and the set useA. The solution is returned in soln.
        work(a,b)=0; soln(a)=0;
        work(a,b)$(useA(a) and useA(b))=coef(a,b);
        soln(a)$useA(a)=rhs(a);
        loop(kk$useA(kk),
            pivmax=smax(a$(useA(a) and ord(a)>=ord(kk)),abs(work(a,kk)));
            abort$(pivmax<1e-13) "Singular conditional system",kk,pivmax;
            pick=smin(a$(useA(a) and ord(a)>=ord(kk) and abs(work(a,kk))=pivmax),ord(a));
            loop(aa$(ord(aa)=pick and not sameas(aa,kk)),
                swaprow(b)$useA(b)=work(kk,b); tmp=soln(kk);
                work(kk,b)$useA(b)=work(aa,b); soln(kk)=soln(aa);
                work(aa,b)$useA(b)=swaprow(b); soln(aa)=tmp;
            );
            pivot=work(kk,kk);
            work(kk,b)$useA(b)=work(kk,b)/pivot;
            soln(kk)=soln(kk)/pivot;
            fac(a)=0;
            fac(a)$(useA(a) and not sameas(a,kk))=work(a,kk);
            work(a,b)$(fac(a) and useA(b) and ord(b)>=ord(kk))=work(a,b)-fac(a)*work(kk,b);
            soln(a)$fac(a)=soln(a)-fac(a)*soln(kk);
        );
        solveGap=smax(a$useA(a),abs(sum(b$useA(b),coef(a,b)*soln(b))-rhs(a)));
        maxLinGap=max(maxLinGap,solveGap);
        abort$(solveGap>1e-8) "Linear solver failed its residual test",solveGap;

        sqty(i)=soln(i); sy(n)=soln(n);
        cLab=sum(i,dl(i)*sqty(i)); cKap=sum(i,dk(i)*sqty(i));
        kkGap=cKap-ktot;
        if(not sameas(stage,'policy') or abs(kkGap)/ktot<2e-14,
            wdone=1;
        else
            if(bracketed=0,
                if(mod(attempt,2)=1,
                    loW=curW; lowGap=kkGap;
                else
                    hiW=curW; highGap=kkGap;
                    if(lowGap*highGap<0,
                        bracketed=1;
                    else
                        rad=rad*2;
                        abort$(rad>=0.8) "Could not bracket the return on capital",lowGap,highGap;
                    );
                );
            else
                if(lowGap*kkGap<=0, hiW=curW; highGap=kkGap; else loW=curW; lowGap=kkGap;);
                if(hiW-loW<2e-14,wdone=1;);
            );
        );
    );
    cYL=cLab+fL; cYK=curW*cKap+fK;
    bc(h)=cb(h)*sy(h);
    ss(n)=sav(n)*sy(n);
    ss(gov)=ss(gov)-sum(i,gc(i,gov)*cp(i))-paygov(gov)*tr;
    cEx=sum(i,ec(i)*sqty(i));
    cSF=sum(i,imp(i)*sqty(i))-cEx+sum(n,xpay(n)*sy(n)-mat0(n,'EXT'))
                 +phl('EXT')*cYL+phk('EXT')*cYK+exCap+exStock-fL-fK;
    cI=(sum(i,depr(i)*sqty(i))+sum(n,ss(n))+cSF-exCap-exStock-sum(i,cp(i)*stock(i)))/pInv;
    abort$(min(cI,curW,smin(i,min(cp(i),sqty(i))),smin(n,sy(n)),smin(h,bc(h)))<=0)
          "Invalid chain solution",stage;
    indicators(stage,'INV')=cI; indicators(stage,'SF')=cSF;
    indicators(stage,'EXP')=cEx; indicators(stage,'WK_pct')=100*(curW-1);
    indicators(stage,metric)$sum(h$cm(h,metric),1)=sum(h$cm(h,metric),
                          bc(h)/exp(sum(i,beta(i,h)*log(cp(i)))));
    indicators(stage,metric)$sum(n$sm(n,metric),1)=sum(n$sm(n,metric),ss(n));
    chainP(stage,i)=cp(i); chainQ(stage,i)=sqty(i);
    chainY(stage,n)=sy(n); chainW(stage)=curW;
    residualK(stage)=kkGap; residualL(stage)=cLab-ltot;
    priceRes(stage)=smax(i,abs(outP(i)-uc(i)-sum(j,io(j,i)*cp(j))));
    coefCheck(stage)=abs(cI-invC-sum(i,invQ(i)*sqty(i))-sum(n,invY(n)*sy(n))/pInv);
    chainGoods(stage,i)=(dc(i)*sqty(i)-sum(j,io(i,j)*sqty(j))-sum(h,beta(i,h)*bc(h))/cp(i)
                  -gv(i)-stock(i)-iw(i)*cI)/q0(i);
    chainYgap(stage,n)=(sy(n)-sum(m,shares(n,m)*sy(m))-phl(n)*cYL-phk(n)*cYK
                  -mat0(n,'EXT')-sum(i,tax(n,i)*sqty(i))-tohh(n)*tr)/y0(n);
    chResidual(stage)=max((abs(kkGap)/ktot)$(not sameas(stage,'stateA')),
                abs(cLab-ltot)/ltot,priceRes(stage),coefCheck(stage)/iTot,
                smax(i,abs(chainGoods(stage,i))),smax(n,abs(chainYgap(stage,n))));
);
scalars metricGap,stateGap,invBench,invA,invPol,effectFixed,effectPrice,addGap;
metricGap=smax(metric,abs(indicators('policy',metric)-indicators('full',metric)));
stateGap=max(smax(i,abs(fullP(i)-chainP('policy',i))),
             smax(i,abs(fullQ(i)-chainQ('policy',i))/q0(i)),
             smax(n,abs(fullY(n)-chainY('policy',n))/y0(n)),
             abs(fullW-chainW('policy')));
invBench=indicators('benchmark','INV'); invA=indicators('stateA','INV');
invPol=indicators('policy','INV');
effectFixed=invA-invBench; effectPrice=invPol-invA;
addGap=abs(effectFixed+effectPrice-(invPol-invBench));
display invBench,invA,invPol,effectFixed,effectPrice,metricGap,stateGap,maxLinGap,chResidual;

* 4. Linear responses at the benchmark. These are analytic derivatives of
*    the ONE-region equations above, in levels (trillion won and price units).
*    They replace finite differences. Diagonal rescaling of intermediate
*    coordinates cancels out in the product giving the P1 contribution.
*    The goods block contains prices, quantities and the return on capital.
*    The second block contains the eight institutions. With R=I-H, the path is
*    (dI/dYfirm) * (R^-1 * dFactorReceipts/dWK)[firm]
*       * (dWK/dY1 | other institutional incomes fixed) * (R^-1*T)[Q1].
sets om "Omitted market" /Other,RealEstate/
     what "Linear system to solve" /allRows,incomeShock,incomeWK,marketQ1,unitRow/
     priceTag(a) / pp01*pp33 /, core(a), coords(a);
parameters
 dp(i,a), dq(i,a), dy(n,a), dw(a), de(a), dLabor(a), dCapital(a), dYL(a), dYK(a),
 dR(i,a), dSales(i,a), dExports(i,a), dSF(a), dInv(a), dPrice(i,a), dInc(n,a), dGoods(i,a),
 dCons(i,a), tradeSlope(i), saveSlope(n), deriv(s,om,a), forecast(s,om),
 pathTerm(om,*), marketSol(om,a), unitSol(a), changeRow(a), corrSol(a);
scalars u, linResidual /0/, rowGap /0/, pathErr /0/, linearGap, shockQ,
        earnWK, invFirm, deltaB, denomRank, rankCheck, responseGap;
core(a)=no; core(i)=yes; core(priceTag)=yes; core('retK')=yes;
coords(a)=core(a); coords(n)=yes;
dp(i,a)=1$link(i,a);
dq(i,a)=1$sameas(i,a);
dy(n,a)=1$sameas(n,a);
dw(a)=1$sameas(a,'retK'); de(a)=1$sameas(a,'fx');
u=0.8*sum(i,lab0(i)*cap0(i)/(lab0(i)+cap0(i)));
dLabor(a)=sum(i,al(i)*dq(i,a))+u*dw(a);
dCapital(a)=sum(i,ak(i)*dq(i,a))-u*dw(a);
dYL(a)=dLabor(a); dYK(a)=dCapital(a)+ktot*dw(a);
tradeSlope(i)=2*es(i)*ds(i)*q0(i);
dR(i,a)=ds(i)*dp(i,a)+es(i)*de(a);
dSales(i,a)=ds(i)*dq(i,a)+tradeSlope(i)*(dp(i,a)-de(a));
dExports(i,a)=es(i)*dq(i,a)+tradeSlope(i)*(de(a)-dp(i,a));
dSF(a)=sum(i,imp(i)*dq(i,a)-dExports(i,a)+(imp(i)-es(i))*q0(i)*de(a))
          +sum(n,xpay(n)*dy(n,a))+phl('EXT')*dYL(a)+phk('EXT')*dYK(a);
dPrice(i,a)=dR(i,a)-sum(j,io(j,i)*dp(j,a))-ak(i)*dw(a)-imp(i)*de(a);
dInc(n,a)=dy(n,a)-sum(m,shares(n,m)*dy(m,a))-phl(n)*dYL(a)-phk(n)*dYK(a)
          -sum(i,tax(n,i)*dq(i,a));
shockQ=0; earnWK=0; invFirm=0; unitSol(a)=0;
loop(s,
    freeze=blocked(s);
    saveSlope(n)=sav(n); saveSlope(h)=(1-freeze)*sav(h);
    dCons(i,a)=sum(h,beta(i,h)*(cb(h)+freeze*sav(h))*dy(h,a)-mat0(i,h)*dp(i,a));
    dInv(a)=sum(i,depr(i)*dq(i,a)-(gv(i)+stock(i)+i0(i))*dp(i,a))
                 +sum(n,saveSlope(n)*dy(n,a))+dSF(a);
    dGoods(i,a)=dSales(i,a)-sum(j,io(i,j)*dq(j,a))-dCons(i,a)-iw(i)*dInv(a);
    loop(om$(sameas(om,'Other') or sameas(s,'base_maintained')),
        loop(what$(sameas(what,'allRows') or
            (sameas(s,'base_maintained') and (sameas(om,'Other') or sameas(what,'marketQ1')))),
            useA(a)=coords(a); useA('fx')=fs(s);
            coef(a,b)=0; rhs(a)=0;
            coef(priceTag,b)=sum(i$link(i,priceTag),dPrice(i,b));
            coef(i,b)=dGoods(i,b);
            rhs(i)=-iw(i)*target;
            if(sameas(om,'RealEstate'),
                coef('KOR_24',b)=dGoods('KOR_32',b); rhs('KOR_24')=-iw('KOR_32')*target;
            );
            coef('KOR_32',b)=dLabor(b); rhs('KOR_32')=0;
            coef('retK',b)=dCapital(b);
            coef(n,b)=dInc(n,b); rhs(n)=tohh(n)*target;
            coef('fx',b)=dSF(b);
            if(sameas(what,'incomeShock') or sameas(what,'incomeWK'),
                useA(a)=no; useA(n)=yes;
                if(sameas(what,'incomeWK'),rhs(n)=-dInc(n,'retK'););
            );
            if(sameas(what,'marketQ1'),
                useA(a)=core(a); rhs(a)=-coef(a,'HH_KOR_Q1');
            );
            if(sameas(what,'unitRow'),
                useA(a)=core(a); rhs(a)=0; rhs('KOR_24')=1;
            );
* In-place Gauss-Jordan elimination with partial row pivoting. The inputs
* are coef, rhs and the set useA. The solution is returned in soln.
        work(a,b)=0; soln(a)=0;
        work(a,b)$(useA(a) and useA(b))=coef(a,b);
        soln(a)$useA(a)=rhs(a);
        loop(kk$useA(kk),
            pivmax=smax(a$(useA(a) and ord(a)>=ord(kk)),abs(work(a,kk)));
            abort$(pivmax<1e-13) "Singular conditional system",kk,pivmax;
            pick=smin(a$(useA(a) and ord(a)>=ord(kk) and abs(work(a,kk))=pivmax),ord(a));
            loop(aa$(ord(aa)=pick and not sameas(aa,kk)),
                swaprow(b)$useA(b)=work(kk,b); tmp=soln(kk);
                work(kk,b)$useA(b)=work(aa,b); soln(kk)=soln(aa);
                work(aa,b)$useA(b)=swaprow(b); soln(aa)=tmp;
            );
            pivot=work(kk,kk);
            work(kk,b)$useA(b)=work(kk,b)/pivot;
            soln(kk)=soln(kk)/pivot;
            fac(a)=0;
            fac(a)$(useA(a) and not sameas(a,kk))=work(a,kk);
            work(a,b)$(fac(a) and useA(b) and ord(b)>=ord(kk))=work(a,b)-fac(a)*work(kk,b);
            soln(a)$fac(a)=soln(a)-fac(a)*soln(kk);
        );
        solveGap=smax(a$useA(a),abs(sum(b$useA(b),coef(a,b)*soln(b))-rhs(a)));
        maxLinGap=max(maxLinGap,solveGap);
        abort$(solveGap>1e-8) "Linear solver failed its residual test",solveGap;

            if(sameas(what,'allRows'),
                deriv(s,om,a)=soln(a);
                forecast(s,om)=sum(a,dInv(a)*soln(a))-target;
                linResidual=max(linResidual,smax(i,abs(sum(a,dGoods(i,a)*soln(a))+iw(i)*target)/q0(i)));
            );
            if(sameas(what,'incomeShock'),shockQ=soln('HH_KOR_Q1'););
            if(sameas(what,'incomeWK'),earnWK=soln('FIRM_KOR'););
            if(sameas(what,'unitRow'),unitSol(a)=soln(a););
            if(sameas(what,'marketQ1'),
                marketSol(om,a)=soln(a);
                invFirm=dInv('FIRM_KOR');
                pathTerm(om,'Q1_shock')=shockQ;
                pathTerm(om,'WK_per_Q1')=soln('retK');
                pathTerm(om,'firm_per_WK')=earnWK;
                pathTerm(om,'I_per_firm')=invFirm;
                pathTerm(om,'P1')=invFirm*earnWK*soln('retK')*shockQ;
                pathTerm(om,'total')=forecast(s,om);
                pathTerm(om,'direct')=-target;
                pathTerm(om,'endogenous')=forecast(s,om)+target;
            );
        );
    );
    if(sameas(s,'base_maintained'),
* A second calculation via the Sherman-Morrison formula. Swapping which
* market is dropped changes just one row of the market block and its RHS.
        changeRow(a)=dGoods('KOR_32',a)-dGoods('KOR_24',a);
        deltaB=-changeRow('HH_KOR_Q1');
        denomRank=1+sum(a$core(a),changeRow(a)*unitSol(a));
        abort$(abs(denomRank)<1e-12) "Singular row update";
        corrSol(a)=marketSol('Other',a)+unitSol(a)*
           (deltaB-sum(b$core(b),changeRow(b)*marketSol('Other',b)))/denomRank;
        rowGap=smax(a$core(a),abs(corrSol(a)-marketSol('RealEstate',a)));
        rankCheck=invFirm*earnWK*corrSol('retK')*shockQ;
        pathErr=abs(rankCheck-pathTerm('RealEstate','P1'));
    );
);
responseGap=smax(a,abs(deriv('base_maintained','Other',a)-deriv('base_maintained','RealEstate',a)));
linearGap=abs(pathTerm('Other','total')-pathTerm('RealEstate','total'));
display pathTerm,forecast,linearGap,linResidual,responseGap,rowGap,pathErr;

* 5. Reference data are consulted only after every economic calculation.
parameters published(item) /
  saving_share_q1 -0.411
  q1_saving_change -4.189
  inv_benchmark 563.107819
  inv_state_a 553.671748
  inv_policy 554.352464
  fixed_price_effect -9.436071
  price_adjustment_effect +0.680716
  total_change -8.755355
  base_maintained -8.755
  base_blocked -5.796
  fs_maintained -12.237
  fs_blocked -8.467
  p1_other +0.4089
  p1_real_estate -0.7261
/, tol(item) /
  saving_share_q1 5e-4
  q1_saving_change 5e-4
  inv_benchmark 5e-7
  inv_state_a 5e-7
  inv_policy 5e-7
  fixed_price_effect 5e-7
  price_adjustment_effect 5e-7
  total_change 5e-7
  base_maintained 5e-4
  base_blocked 5e-4
  fs_maintained 5e-4
  fs_blocked 5e-4
  p1_other 5e-5
  p1_real_estate 5e-5
/, resultVal(item), delta(item), passFlag(item);
scalars useRef, passCount, runOK, checkChain, checkAdd, checkGrid, checkPath,
        cnsGridGap, cnsCurveGap, cnsOmitGap, maxCh, chainMoney, chainPct;
resultVal('saving_share_q1')=sav('HH_KOR_Q1');
resultVal('q1_saving_change')=indicators('full','HH1')-indicators('benchmark','HH1');
resultVal('inv_benchmark')=invBench;
resultVal('inv_state_a')=invA;
resultVal('inv_policy')=fullInv;
resultVal('fixed_price_effect')=effectFixed;
resultVal('price_adjustment_effect')=effectPrice;
resultVal('total_change')=fullInv-invBench;
resultVal('base_maintained')=endings('base_maintained');
resultVal('base_blocked')=endings('base_blocked');
resultVal('fs_maintained')=endings('fs_maintained');
resultVal('fs_blocked')=endings('fs_blocked');
resultVal('p1_other')=pathTerm('Other','P1');
resultVal('p1_real_estate')=pathTerm('RealEstate','P1');
useRef=(target=10);
delta(item)=resultVal(item)-published(item);
passFlag(item)=(abs(delta(item))<=tol(item));
passCount=sum(item,passFlag(item));
maxCh=smax(stage$chain(stage),chResidual(stage));
chainMoney=smax(metric$(not sameas(metric,'WK_pct')),
                 abs(indicators('policy',metric)-indicators('full',metric)));
chainPct=abs(indicators('policy','WK_pct')-indicators('full','WK_pct'));
checkChain=(metricGap<=1e-6 and stateGap<=1e-8 and maxCh<=1e-8);
checkAdd=(addGap<=1e-9*max(1,abs(invPol-invBench)));
cnsGridGap=abs(endings('base_maintained')-resultVal('total_change'));
cnsCurveGap=smax((s,t),curve(s,t,'residual'));
cnsOmitGap=smax((s,t),curve(s,t,'omitted_market'));
checkGrid=(maxeq<=1e-8 and maxomit<=1e-8 and cnsGridGap<=1e-6
           and nsolves=1+card(s)*card(t) and maxacct<=1e-6);
checkPath=(max(linResidual,responseGap,linearGap,rowGap,pathErr,maxLinGap)<=1e-7
         and ((target=0) or (pathTerm('Other','P1')*pathTerm('RealEstate','P1')<0)));
runOK=((not useRef or passCount=card(item)) and checkChain and checkAdd and checkGrid and checkPath);

files overview / '%prefix%_summary.csv' /, states / '%prefix%_states.csv' /,
      pathways / '%prefix%_paths.csv' /, audit / '%prefix%_checks.txt' /;
overview.pw=500; overview.nz=1e-25;
put overview 'id,item,unit,calculated_value,paper_value,difference,tolerance,check'/;
loop(item,
    put overview item.tl:0,',"' item.te(item):0 '",';
    if(sameas(item,'saving_share_q1'), put 'share,'; else put 'trillion KRW,';);
    put resultVal(item):0:12,',';
    if(useRef,
        if(tol(item)=0.0005,put published(item):0:3;
        elseif tol(item)=0.00005,put published(item):0:4;
        else put published(item):0:6;);
        put ',',delta(item):0:14,',',tol(item):0:8,',';
        if(passFlag(item),put 'PASS'/;else put 'FAIL'/;);
    else
        put ',,,SKIP'/;
    );
);
putclose overview;
states.pw=500; states.nz=1e-25;
put states 'indicator,unit,benchmark,state_A,policy_chain,policy_full,chain_minus_full'/;
loop(metric,
    put states;
    if(sameas(metric,'CENTRAL'),put 'GOV_C,';else put metric.tl:0,',';);
    if(sameas(metric,'WK_pct'),put 'percent,';else put 'trillion KRW,';);
    put indicators('benchmark',metric):0:12,',',indicators('stateA',metric):0:12,',',
        indicators('policy',metric):0:12,',',indicators('full',metric):0:12,',',
        (indicators('policy',metric)-indicators('full',metric)):0:15/;
);
putclose states;
pathways.pw=500; pathways.nz=1e-25;
put pathways 'omitted_market,Q1_shock,WK_per_Q1,firm_per_WK,I_per_firm,P1,direct,endogenous,total_linear'/;
loop(om,
    put pathways om.tl:0,',',pathTerm(om,'Q1_shock'):0:14,',',pathTerm(om,'WK_per_Q1'):0:16,',',
         pathTerm(om,'firm_per_WK'):0:14,',',pathTerm(om,'I_per_firm'):0:14,',',
         pathTerm(om,'P1'):0:14,',',pathTerm(om,'direct'):0:14,',',
         pathTerm(om,'endogenous'):0:14,',',pathTerm(om,'total'):0:14/;
);
putclose pathways;

audit.pw=240; audit.nz=1e-25;
put audit 'GlassBox CGE | Korea 2020 | Native GAMS / CONOPT' /
          'Transfer to Q1 = ' target:0:6 ' trillion KRW. Wage is normalized to one.' /;
if(runOK,put 'Overall numerical checks: PASS'/;else put 'Overall numerical checks: FAIL'/;);
if(useRef,
   put 'Paper entries within rounding tolerance: ' passCount:0:0 ' / ' card(item):0:0 /;
else
   put 'Paper checks: SKIP (references apply only to the 10 trillion KRW transfer)' /;
);
put / 'INPUT AND SIMULTANEOUS SOLUTION' /
    'SAM: 46 accounts, 1540 nonzero entries. Maximum floating-point imbalance (KRW): '
                  (samGap*1e12):0:3 /
    'Direct solve MODELSTAT: ' fullMS:0:0 '   SOLVESTAT: ' fullSS:0:0 /
    'CNS equations: ' korea.numEqu:0:0 '   variables: ' korea.numVar:0:0 /
    'CNS solves: ' nsolves:0:0 ' (one direct policy solve and four paths of ' card(t):0:0 ' points)' /
    'Direct solve, largest scaled residual: ' fullRes:0:17 /
    'Direct solve, omitted market: ' fullWalras:0:17 /
    'Investment at benchmark: ' invBench:0:12 ' trillion KRW' /
    'Investment at policy equilibrium (CNS): ' fullInv:0:12 /
    'Change from benchmark (CNS): ' (fullInv-invBench):0:12 //
    '1. INDEPENDENT CHAIN VS. SIMULTANEOUS MODEL    ';
if(checkChain,put 'PASS'/;else put 'FAIL'/;);
put 'Maximum difference across 16 amounts (trillion KRW): ' chainMoney:0:14 /
    'Difference in return on capital (percentage points): ' chainPct:0:14 /
    'Largest normalized state difference: ' stateGap:0:16 /
    'Limits: 1e-6 for each indicator, 1e-8 for states and chain residuals.' /
    'The intermediate state does not impose capital clearing.' /
    'State             Capital gap        Labor gap        Max tested residual' /;
loop(stage$chain(stage),put stage.tl:14 residualK(stage):16:10 residualL(stage):17:10 chResidual(stage):27:17 /;);
put / '2. DECOMPOSITION OF REAL DOMESTIC INVESTMENT    ';
if(checkAdd,put 'PASS'/;else put 'FAIL'/;);
put 'Fixed-price effect: ' effectFixed:0:12 '   Price-adjustment effect: ' effectPrice:0:12 /
    'Sum: ' (effectFixed+effectPrice):0:12 '   Chain total: ' (invPol-invBench):0:12 '   Gap: ' addGap:0:16 //
    '3. FOUR SETTINGS AND THE OMITTED MARKET    ';
if(checkGrid,put 'PASS'/;else put 'FAIL'/;);
put 'base = trade exchange rate fixed. fs = foreign saving fixed.' /
    'blocked = hold net saving at the benchmark for every household quintile.' /
    'Setting                Actual change        Linear forecast  (trillion KRW)' /;
loop(s,put s.tl:20 endings(s):17:10 forecast(s,'Other'):23:10 /;);
put 'Largest scaled equation residual on the four paths: ' cnsCurveGap:0:17 /
    'Largest omitted-market residual on the four paths: ' cnsOmitGap:0:17 /
    'Largest household accounting gap (trillion KRW): ' maxacct:0:16 /
    'Direct/continuation difference in investment change: ' cnsGridGap:0:14 /
    'Residual limit: 1e-8. Investment and household accounting gap limits: 1e-6.' //
    '4. PATH P1 AND EQUATION OMISSION    ';
if(checkPath,put 'PASS'/;else put 'FAIL'/;);
put 'Income Q1 -> return on capital -> enterprise income -> real domestic investment' /
    'Market omitted        Contribution         Direct      Endogenous        Linear total' /;
loop(om,put om.tl:17 pathTerm(om,'P1'):17:10 pathTerm(om,'direct'):16:10
                  pathTerm(om,'endogenous'):17:10 pathTerm(om,'total'):19:10/;);
put 'Difference in total linear response: ' linearGap:0:16 /
    'Maximum state difference across omissions: ' responseGap:0:16 /
    'Largest linearized goods residual including omitted equations: ' linResidual:0:16 /
    'Maximum linear solve residual: ' maxLinGap:0:16 /
    'P1 for RealEstate by independent one-row update: ' rankCheck:0:12 /
    'P1 update error: ' pathErr:0:16 /
    'Linear checks use a 1e-7 tolerance. The sign test applies for a positive transfer.' //
    'Scope: numerical replication, not a proof of uniqueness or a source-data audit.' /
    'The chain uses fixed-point prices and pivoted elimination. P1 uses analytic derivatives.' /;
putclose audit;

$ifthen %exportSAM%==1
files inputDump / '%prefix%_sam.csv' /, labDump / '%prefix%_accounts.csv' /;
inputDump.pw=5000; inputDump.nz=1e-25;
put inputDump 'receipts_by_payments_million_KRW';
loop(ac,put ',' ac.tl:0;); put /;
loop(ac,put ac.tl:0;loop(ac2,put ',' raw(ac,ac2):0:6;);put /;);
putclose inputDump;
put labDump 'account_code,account_name'/;
loop(ac,put ac.tl:0 ',"' a.te(ac):0 '"'/;);
putclose labDump;
$endif

display resultVal,checkChain,checkAdd,checkGrid,checkPath,runOK;
if(useRef,
    put_utility 'log' / 'GlassBox: ' passCount:0:0 ' / 14 reported values within tolerance.';
);
put_utility 'log' / 'Change in real domestic investment (trillion KRW): ' (fullInv-invBench):0:9;
abort$(not runOK) "Validation failed. See %prefix%_summary.csv and %prefix%_checks.txt";
put_utility 'log' / 'GlassBox PASS. Read %prefix%_summary.csv and %prefix%_checks.txt';

* # Data sources
*
* ## The benchmark SAM
*
* The input matrix was copied from Benchmark_SAM_2020.xlsx in the core replication package.
*
* - 46 accounts: 33 industries, 2 factors of production (labor, capital), enterprises, households in 5 income quintiles, central government (with social security funds), local governments, the capital account, inventories and the rest of the world. ACCOUNT_LABELS lists the codes and English names.
* - Each entry is the amount paid by the column account to the row account.
* - Unit: million won, rounded to six decimal places. After rounding, the row and column totals of an account differ by at most 5 won. The tables of the paper are in trillion won.
* - One national region, year 2020.
* - The SAM was built by the authors. Sections 3.1 and SI1 of the paper describe the method.
*
* ## Statistics from which the SAM was built
*
* The source files are not part of this edition. They can be obtained from their publishers.
*
* | Statistic | Publisher | Where to find it |
* |---|---|---|
* | 2020 regional input-output tables (producer prices, 33 sectors) | Bank of Korea | Press release on the 2020 regional input-output tables (2 July 2025), https://www.bok.or.kr |
* | Income accounts by institutional sector, 2020 (table 2.1.4.2) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
* | Total revenue, total expenditure and net lending of general government by subsector, 2020 (table 2.1.8.3) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
* | Final consumption expenditure of households by purpose, 2020 (table 2.1.7.1.3) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
* | Final consumption expenditure of non-profit institutions serving households by purpose, 2020 (table 2.1.7.3.1) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
* | Household distributional accounts, 2018-2024 (table 2.1.11.1, experimental statistics) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
* | Household income and expenditure by income quintile, 2020 (table DT_1L9U103) | Statistics Korea, now the Ministry of Data and Statistics | KOSIS, https://kosis.kr |
* | Survey of Household Finances and Living Conditions, 2021 survey (income of 2020), household-level data, DOI 10.23333/PN.50150141.V3.1 | Statistics Korea, Financial Supervisory Service and Bank of Korea | MDIS, https://mdis.kostat.go.kr |
*
* The household-level data of the survey must be obtained directly from the Microdata Integrated Service (MDIS). This edition holds no household-level data.
*
* ## Terms of use
*
* - The MIT License below covers the program code only.
* - It does not cover the benchmark SAM or the statistics listed above. The statistics remain subject to the terms of use of their publishers. Give the source when you use them.
* - The benchmark SAM is a compilation made by the authors from those statistics. Cite the paper when you use it.
*
* MIT License
*
* Copyright (c) 2026 Ji-Won Park and Woosung Kim
*
* Permission is hereby granted, free of charge, to any person obtaining a copy
* of this software and associated documentation files (the "Software"), to deal
* in the Software without restriction, including without limitation the rights
* to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
* copies of the Software, and to permit persons to whom the Software is
* furnished to do so, subject to the following conditions:
*
* The above copyright notice and this permission notice shall be included in all
* copies or substantial portions of the Software.
*
* THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
* IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
* FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
* AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
* LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
* OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
* SOFTWARE.
