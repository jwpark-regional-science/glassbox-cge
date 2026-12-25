#!/usr/bin/env python3
"""From Black Box to Glass Box
Explaining and Verifying Policy Effects in a Computable General Equilibrium Model of Korea

Single-file edition of the core replication package. Authors: Ji-Won Park and Woosung Kim.

Quick start (Python 3.11 or newer)
    python -m pip install "numpy>=2.0" "scipy>=1.13"
    python GlassBox_CGE.py

In VS Code, select this Python environment and choose Run Python File.
The code is divided into 12 sections that can be folded in the editor.
No other input file, spreadsheet software, GAMS, or network access is needed for
the calculation. The default output folder is glassbox_results next to this
file. A number is added if that folder already exists. To inspect the full SAM
and its account labels, use the optional command
    python GlassBox_CGE.py --export-sam

Read main() for the run sequence. To follow the three states of the computation
chain, see solve_chain(). To see exactly what enters the calculations, search
for ACCOUNT_LABELS and BENCHMARK_ROWS below. All 2,116 values are plain text.
PAPER_ROWS is only a set of reference values for checks after the calculations.

Policy experiment: the central government transfers 10 trillion won to Q1
households with no additional financing. We solve the model, solve the chain
separately, compare four combinations of household saving response and closure,
and compute P1 under two omitted equations. A successful run means that 14
reported entries and four numerical checks pass. It does not establish uniqueness.

Scope: the starting point is the completed benchmark SAM. This core edition
does not reconstruct the SAM from source files or cover the comparison SAM,
all tables and figures, the 56 prediction cases, 2,700 scenarios, the remaining
72 omission conventions, equilibrium certification, or the GAMS comparison.

Tested on Windows with these environments:
    Python 3.12.16, NumPy 2.5.5, SciPy 1.16.3
    Python 3.14.7,  NumPy 2.5.5, SciPy 1.18.1
See the last section for data sources, terms of use and the original MIT
license for the code.
"""

import argparse
import contextlib
import copy
import csv
import datetime
import hashlib
import io
import math
import sys
import time
import types
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

try:
    import numpy as np
    import scipy
    from scipy.optimize import root
except ImportError as exc:
    raise SystemExit(
        f"Could not load the numerical packages ({exc}).\n"
        "Install them in this Python environment with:\n"
        '  python -m pip install "numpy>=2.0" "scipy>=1.13"'
    ) from exc

if not __debug__:
    raise SystemExit("Run without -O so that all numerical checks are enabled.")

# region 1. Benchmark SAM: verify the original account order and values
# ----------------------------------------------------------------------------------------

N = 46
VALUES_SHA256 = "77bb17d32808b32019be77ce3fb692cceed09baf257d27b847a1a6b54e22b9cf"


class SamError(ValueError):
    """The embedded matrix or its account codes fail the original input check."""


def read_sam():
    """Read the matrix in million won. Rows receive and columns pay."""
    # KOR is the human-readable alias for the national identifier in the
    # original workbook. Restore that identifier for the integrity test.
    national_id = "\uc804\uad6d"
    codes = [code.replace("KOR", national_id) for code, _ in ACCOUNT_LABELS]
    values = np.array(list(csv.reader(io.StringIO(BENCHMARK_ROWS.strip()))), dtype=float)
    if len(codes) != N or values.shape != (N, N) or not np.isfinite(values).all():
        raise SamError("The embedded SAM must contain 46 accounts and 46 x 46 finite numbers.")
    return codes, values


def export_sam(directory, matrix):
    """Write optional inspection copies. The model never reads these files."""
    with (directory / "accounts.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["position", "account_code", "account_name"])
        for i, (code, name) in enumerate(ACCOUNT_LABELS, 1):
            writer.writerow([i, code, name])
    labels = [code for code, name in ACCOUNT_LABELS]
    with (directory / "benchmark_sam.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["receipts / payments (million won)", *labels])
        for code, row in zip(labels, matrix, strict=True):
            writer.writerow([code, *[repr(float(v)) for v in row]])


def values_digest(codes, M):
    """SHA-256 of the codes and the values, written as text. It does not depend on how the source file was saved."""
    lines = [",".join(codes)] + [",".join(repr(float(x)) for x in row) for row in M]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def check_sam(codes, M, file_name="embedded SAM"):
    """Stop if the values are not those of the benchmark SAM of the paper. Return facts about the SAM for the report.
    The values are used as they are read; nothing is adjusted."""
    got = values_digest(codes, M)
    if got != VALUES_SHA256:
        raise SamError(
            f"The values in the {file_name} are not the values of the benchmark SAM of the paper.\n"
            f"  SHA-256 of the codes and values read: {got}\n"
            f"  SHA-256 expected:                     {VALUES_SHA256}\n"
            "  Use the original single-file script. The results of the paper are compared only with this SAM."
        )
    D = [
        [Decimal(repr(float(x))) for x in row] for row in M
    ]  # exact decimal values, so that the totals have no rounding error
    gap = [
        abs(sum(D[i]) - sum(r[i] for r in D)) * 1000000 for i in range(len(codes))
    ]  # row total minus column total, in won
    return dict(
        accounts=len(codes),
        values_sha256=got,
        largest_row_column_gap_won=float(max(gap)),
        accounts_with_gap=sum(g != 0 for g in gap),
    )


# endregion

# region 2. Check equilibrium residuals and economic admissibility
# ----------------------------------------------------------------------------------------

# feasibility check (GAMS-style model status) of a CGE solution found with scipy
# =============================================================================
# The check made in Python corresponds to the GAMS CNS + CONOPT message
# '** Feasible solution to a square system.' and to ModelStat.
#
# Criteria (checked directly, apart from solver.success):
#   feasible  =  residuals are finite (no NaN/Inf)
#              and max|scaled residual| <= eq_tol
#              and no domain (positivity) violation
#              and |walras| <= walras_tol   (only if walras_tol is given; otherwise not checked)
#
# Status codes (similar to GAMS ModelStat):
#   16 Solved                 - feasible solution to a square system
#    5 Locally Infeasible     - the solver stopped, but residuals or domain are violated
#    6 Intermediate Infeasib. - the solver did not converge and the residuals are large
#   13 Error                  - NaN/Inf found
#


@dataclass
class FeasibilityReport:
    status_code: int
    status: str
    feasible: bool
    solver_success: bool
    solver_message: str
    finite: bool
    max_scaled_residual: float
    rms_scaled_residual: float
    max_domain_violation: float
    walras_residual: float
    n_bad_equations: int
    worst_equations: list = field(default_factory=list)
    bad_variables: list = field(default_factory=list)
    # kept apart: whether the check was made, its result, and the list of problems
    walras_checked: bool = False
    walras_ok: bool = True
    n_bad_variables: int = 0
    issues: list = field(default_factory=list)


def _normalise_names(names, n, prefix):
    """Check the length of the list of names."""
    if names is None:
        return [f"{prefix}_{k}" for k in range(n)]
    result = [str(v) for v in names]
    if len(result) != n:
        raise ValueError(f"{prefix} has {len(result)} names - expected {n} names")
    return result


def check_square_system(
    x,
    residual,
    *,
    lb=None,
    strict_lb=True,
    eq_names=None,
    var_names=None,
    eq_tol=1e-8,
    dom_tol=0.0,
    walras=np.nan,
    walras_tol=None,
    solver_success=True,
    solver_message="",
    top=5,
):
    """
    x         : solution vector (sol.x)
    residual  : vector of scaled residuals at the solution (sol.fun; residuals that
                the model has already scaled are used as they are)
    lb        : lower bound of the domain (for example, positive prices and output).
                strict_lb=True: x > lb is required (x = lb is also a violation).
                strict_lb=False: x >= lb is required; values below lb by up to dom_tol are accepted.
    walras    : residual of the omitted equation (the market equation left out by Walras' law), computed after the solve
    walras_tol: if given, |walras| <= walras_tol is part of the feasibility check.
                If None (default), the residual is only reported.
    """
    # -- Check the inputs --
    x = np.asarray(x, dtype=float).reshape(-1)
    r = np.asarray(residual, dtype=float).reshape(-1)
    if x.size == 0:
        raise ValueError("The solution vector x is empty.")
    if r.size == 0:
        raise ValueError("The residual vector is empty.")
    if x.size != r.size:
        raise ValueError(f"the system is not square: {x.size} variables, {r.size} equations")
    for name, value in {"eq_tol": eq_tol, "dom_tol": dom_tol}.items():
        if not np.isscalar(value) or not np.isfinite(float(value)) or float(value) < 0:
            raise ValueError(f"{name} must be a finite non-negative scalar.")
    if walras_tol is not None:
        if not np.isscalar(walras_tol) or not np.isfinite(float(walras_tol)) or float(walras_tol) < 0:
            raise ValueError("walras_tol must be None or a finite non-negative scalar.")
    if not isinstance(top, (int, np.integer)) or top < 1:
        raise ValueError("top must be an integer of 1 or more.")
    eq_names = _normalise_names(eq_names, r.size, "eq")
    var_names = _normalise_names(var_names, x.size, "x")

    finite = bool(np.isfinite(x).all() and np.isfinite(r).all())
    absr = np.abs(r)
    maxres = float(absr.max()) if finite else float("inf")
    rmsres = float(np.sqrt((r * r).mean())) if finite else float("inf")

    # -- Domain (lower bound) check: whether a bound is violated and by how much are kept apart --
    if lb is None:
        domain_bad = np.zeros(x.shape, dtype=bool)
        dom_vio = np.zeros_like(x)
    else:
        lb = np.broadcast_to(np.asarray(lb, dtype=float), x.shape).copy()
        if not np.isfinite(lb).all():
            raise ValueError("lb contains NaN/Inf.")
        raw_vio = lb - x
        if strict_lb:  # strict: x > lb (x = lb is also a violation)
            domain_bad = x <= lb
            dom_vio = np.where(domain_bad, np.maximum(raw_vio, np.finfo(float).eps), 0.0)
        else:  # not strict: x >= lb, with a tolerance of dom_tol
            domain_bad = raw_vio > dom_tol
            dom_vio = np.maximum(raw_vio, 0.0)
    domain_ok = bool(finite and not domain_bad.any())
    maxdom = float(dom_vio.max()) if x.size else 0.0

    # -- Check of the omitted equation (only if walras_tol is given) --
    walras_checked = walras_tol is not None
    if walras_checked:
        walras_ok = bool(np.isfinite(walras) and abs(float(walras)) <= float(walras_tol))
    else:
        walras_ok = True

    order = np.argsort(-absr)[:top]
    worst = [(eq_names[k], float(r[k])) for k in order]
    badv = [(var_names[k], float(x[k])) for k in np.where(domain_bad)[0]]
    nbad = int((absr > eq_tol).sum())

    residual_ok = finite and maxres <= eq_tol
    issues = []
    if not finite:
        issues.append("NaN/Inf")
    if finite and not residual_ok:
        issues.append(f"residuals above eq_tol ({nbad} equations)")
    if not domain_ok:
        issues.append(f"lower bound violated ({int(domain_bad.sum())} variables)")
    if walras_checked and not walras_ok:
        issues.append(f"Walras {float(walras):.3e} > {float(walras_tol):g}")

    feasible = residual_ok and domain_ok and walras_ok
    if not finite:
        code, txt = 13, "Error - NaN/Inf in solution or residuals"
    elif feasible:
        code, txt = 16, "Solved - ** Feasible solution to a square system."
    elif solver_success:
        code, txt = 5, ("Locally Infeasible - " + "; ".join(issues))
    else:
        code, txt = 6, "Intermediate Infeasible - solver did not converge"

    return FeasibilityReport(
        code,
        txt,
        feasible,
        bool(solver_success),
        str(solver_message),
        finite,
        maxres,
        rmsres,
        maxdom,
        float(walras),
        nbad,
        worst,
        badv,
        walras_checked,
        walras_ok,
        int(domain_bad.sum()),
        issues,
    )


def print_report(rep, title="python-cns"):
    """Report in the style of the SOLVE SUMMARY of a GAMS listing (.lst) file."""
    bar = "-" * 66
    print(bar)
    print(f"        S O L V E    S U M M A R Y   ({title})")
    print(f"  MODEL STATUS  : {rep.status_code:>2d}  {rep.status}")
    print(f"  solver success: {rep.solver_success}   ({rep.solver_message})")
    print(
        f"  max|scaled residual| = {rep.max_scaled_residual:.3e}   RMS = {rep.rms_scaled_residual:.3e}"
    )
    wtag = ("PASS" if rep.walras_ok else "FAIL") if rep.walras_checked else "NOT CHECKED"
    print(
        f"  domain violation     = {rep.max_domain_violation:.3e}"
        f" (count {rep.n_bad_variables})"
        f"   Walras = {rep.walras_residual:.3e} [{wtag}]"
    )
    print(f"  equations above eq_tol = {rep.n_bad_equations}")
    if not rep.feasible:
        print("  Worst equations:")
        for nm, v in rep.worst_equations:
            print(f"    {nm:24s} {v:+.3e}")
        for nm, v in rep.bad_variables[:5]:
            print(f"    [domain] {nm:14s} = {v:.3e}")
    print(bar)


def status_line(rep):
    """One-line summary for a loop over many solves (parameter sweep)."""
    tag = (
        "SOLVED"
        if rep.feasible
        else ("LOC-INFES" if rep.status_code == 5 else "NO-CONV" if rep.status_code == 6 else "ERROR")
    )
    return f"{tag:9s} res={rep.max_scaled_residual:.1e} walras={rep.walras_residual:.1e}"


# endregion

# region 3. Calibrate and solve the full CGE model
# ----------------------------------------------------------------------------------------

# CGE model, general in the number of regions R, with a feasibility check
# =============================================================================
# The model code is general in the number of regions R; this package uses one
# region, R = 1.
#
# Account layout:
#   [R x 33 goods] + [labor, capital] + [enterprises R] + [households 5R] + [government 1+R]
#   + [capital account, inventories, rest of the world]  ->  n = 40R + 6 accounts  (R = 1 -> 46)
#   R is found from the size of the matrix: R = (n - 6) / 40
#
# Model: intermediate inputs (Leontief) + CES value added (labor, capital)
#       + CES over goods from R source regions (sigma = 2)
#       + CET between exports and domestic sales (psi = 2) + Cobb-Douglas consumption
#       + savings-driven investment + transfers of institutions in proportion to income
#       (fixed-share fallback for product-buyer pairs with negative or zero values;
#       inventories are financed from the investment budget)
#
# Feasibility check:
#   In addition to check_square_system (GAMS MODEL STATUS 16/5/6/13):
#   - the residual of the omitted equation (the market equation left out by Walras' law,
#     evaluated after the solve) is part of the check
#   - the economic domain of the solution (prices, output, income, consumption budgets,
#     factor demand, exports and investment are not negative) is checked after the solve;
#     a solution that is not possible in economic terms gets STATUS 5 even when the
#     residuals are small
#   - the omitted equation is the goods market equation of the last active good
#     (inactive goods and shut-down goods are taken into account)
#
# Shock keys:
#   gov_trans   scalar or vector of length 5R - transfer from the central government to
#               households (per cell, million won)
#   tfp         scalar or vector of length NG (positive) - multiplier on total factor
#               productivity
#   kscale      scalar (positive) - multiplier on the national capital supply
#               (for recursive dynamics)
#   hh_govpay_mult  scalar or vector of length 5R - multiplier on all household payments
#               to government
#      (note) The multiplier applies to all payments from the household columns to the
#        government rows (direct taxes + social contributions + the D.4/D.7 flows received
#        by government), not to direct taxes only.
#        (The old key dtax_mult is still accepted: same behaviour, one warning.)
#
# Assumptions of the model
#   1) One national labor market (one wage, WL = 1, the numeraire)
#   2) One national rate of return on capital (WK): capital moves freely between regions
#   3) kscale is a multiplier on the national capital supply, not a regional one
#   4) Government consumption (G0) and inventories (INV0) are fixed in real terms
#   5) World prices and the exchange rate are fixed (PWE = PWM = 1); foreign savings are
#      endogenous
#   6) Fixed elasticities: substitution between regional goods sigma_A = 2,
#      value added sigma_VA = 0.8, CET psi = 2
#
# Use:
#   The model is built with FullModel(M, codes=codes) from a 46 x 46 matrix M in million won
#   and the list of account codes, and solved with solve(shock=...):
#   m = FullModel(M, codes=codes)
#   sol, rep = m.solve(shock={...})

SIG_VA, SIG_A, SIG_T = 0.8, 2.0, 2.0
PWE = PWM = 1.0
NS = 33


# -------------------------------------------------------------


def _validate_codes(codes, R, N=NS):
    """Check the economic order of the account codes against the 40R+6 layout.
    A SAM whose rows and columns are reordered together still passes the balance and
    label checks, but the mapping of regions and industries is then wrong. The region
    names are therefore read from the goods blocks, the full list of codes is rebuilt,
    and it is compared with the input."""
    if codes is None:
        return
    expected_n = 40 * R + 6
    if len(codes) != expected_n:
        raise ValueError(f"number of account codes {len(codes)} - expected {expected_n} (=40R+6)")
    regions = []
    for r in range(R):
        block = [str(c) for c in codes[r * N : (r + 1) * N]]
        if not block[0].endswith("_00"):
            raise ValueError(
                f"wrong format of the first goods account: {block[0]} (expected: <region>_00)"
            )
        region = block[0][:-3]
        if list(block) != [f"{region}_{i:02d}" for i in range(N)]:
            raise ValueError(f"{region} goods accounts are not in the expected order")
        regions.append(region)
    if any(not r.strip() for r in regions):
        raise ValueError("An empty region name was found.")
    if len(set(regions)) != R:  # block duplicate region names
        raise ValueError(f"duplicate region names: {regions}")
    code_str = [str(c) for c in codes]
    if len(set(code_str)) != len(code_str):
        dup = sorted({c for c in code_str if code_str.count(c) > 1})
        raise ValueError(f"duplicate account codes found: {dup[:10]}")
    expected = (
        [f"{r}_{i:02d}" for r in regions for i in range(N)]
        + ["LAB", "CAP"]
        + [f"FIRM_{r}" for r in regions]
        + [f"HH_{r}_Q{q}" for r in regions for q in range(1, 6)]
        + ["GOV_C"]
        + [f"GOV_{r}" for r in regions]
        + ["IDT", "INV", "EXT"]
    )
    if [str(c) for c in codes] != expected:
        k = next(i for i, (a, b) in enumerate(zip(codes, expected)) if str(a) != b)
        raise ValueError(
            f"account order differs at position {k}: input={codes[k]}, expected={expected[k]}"
        )


class FullModel:
    def __init__(self, M, R=None, codes=None):
        n = M.shape[0]
        if R is None:
            if (n - 6) % 40 != 0:
                raise ValueError(f"number of accounts {n} does not fit the 40R+6 layout")
            R = (n - 6) // 40
        self.R, self.N = R, NS
        self.NG = NG = R * NS
        _validate_codes(codes, R)  # check the economic order
        self.codes = codes
        self.LB, self.KB = NG, NG + 1
        self.FIRM = list(range(NG + 2, NG + 2 + R))
        self.HH = list(range(NG + 2 + R, NG + 2 + 6 * R))
        self.GOV = list(range(NG + 2 + 6 * R, NG + 3 + 7 * R))
        self.CAP, self.INV, self.ROW = NG + 3 + 7 * R, NG + 4 + 7 * R, NG + 5 + 7 * R
        self.INST = self.FIRM + self.HH + self.GOV
        self.nf, self.nh, self.ng = R, 5 * R, 1 + R
        self.hh_s = slice(self.nf, self.nf + self.nh)
        self.gv_s = slice(self.nf + self.nh, self.nf + self.nh + self.ng)
        if M.shape != (n, n) or n != NG + 7 * R + 6:
            raise ValueError(f"SAM size {M.shape} - does not fit the layout (40R+6={NG + 7 * R + 6})")
        if not np.isfinite(M).all():
            raise ValueError("The SAM contains NaN/Inf.")
        imb = np.abs(M.sum(1) - M.sum(0)).max() / max(M.sum(1).max(), 1)
        if imb >= 1e-9:
            raise ValueError(f"SAM is not balanced (relative {imb:.2e})")
        # Block a raw (original-account) SAM: negative blocks would be hidden silently
        # by the CES fallback, so only the SAM prepared for the CGE model is accepted
        tol = -1e-6
        if (M[:NG, :NG] < tol).any():
            raise ValueError(
                "Negative value in the intermediate input block - use the SAM prepared for the CGE model, not a raw SAM."
            )
        if (M[np.ix_(range(NG), self.HH)] < tol).any():
            raise ValueError(
                "Negative value in the household consumption block - use the SAM prepared for the CGE model."
            )
        if (M[:NG, self.CAP] < tol).any():
            raise ValueError(
                "Negative value in the fixed investment column - use the SAM prepared for the CGE model."
            )
        self.M = M
        self._warned_dtax_alias = False
        self._calibrate()

    # -- Calibration ------------------------------------------
    def _calibrate(self):
        M, R, N, NG = self.M, self.R, self.N, self.NG
        P = {}
        QD0 = M[:NG].sum(1)
        P["QD0"] = QD0
        act = QD0 > 1e-6
        P["act"] = act
        QD0s = np.where(act, QD0, 1.0)
        P["QD0s"] = QD0s
        if not act.any():
            raise ValueError("No active goods - check the SAM")
        P["walras_idx"] = int(np.flatnonzero(act)[-1])  # the last active good
        if (~act).any() and self.codes:
            off = [self.codes[g] for g in np.where(~act)[0]]
            print(f"  [inactive goods: {len(off)} - price fixed at 1, output fixed at 0]:", off)
        rho = (SIG_A - 1) / SIG_A

        XI = M[:NG, :NG].reshape(R, N, NG).transpose(1, 0, 2)  # [i, src, a]
        TOT = XI.sum(1)
        P["aio"] = TOT / QD0s
        mask = (XI >= 0).all(1) & (TOT > 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.where(mask[:, None, :], XI, 0.0) ** (1 - rho)
            d = np.where(np.isfinite(d), d, 0.0)
            ds = d.sum(1, keepdims=True)
            d = np.where(ds > 0, d / ds, 1.0 / R)
            A = np.where(mask, (d**SIG_A).sum(1) ** (1 / (1 - SIG_A)), 1.0)
        s_fix = np.divide(
            XI, TOT[:, None, :], out=np.full_like(XI, 1.0 / R), where=np.abs(TOT[:, None, :]) > 0
        )
        P.update(i_d=d, i_A=A, i_mask=mask, i_sfix=s_fix)

        P["am"] = M[self.ROW, :NG] / QD0s
        P["tax"] = M[self.GOV[0] : self.GOV[-1] + 1, :NG] / QD0s  # [1+R, a]
        P["dep"] = M[self.CAP, :NG] / QD0s

        L0 = M[self.LB, :NG]
        K0 = M[self.KB, :NG]
        QVA0 = L0 + K0
        P["a_va"] = QVA0 / QD0s
        rv = (SIG_VA - 1) / SIG_VA
        with np.errstate(divide="ignore", invalid="ignore"):
            dl = np.where(L0 > 0, L0 ** (1 - rv), 0.0)
            dk = np.where(K0 > 0, K0 ** (1 - rv), 0.0)
            s = dl + dk
            dl = np.where(s > 0, dl / s, 0.5)
            dk = 1 - dl
            core = dl * np.where(L0 > 0, L0**rv, 0) + dk * np.where(K0 > 0, K0**rv, 0)
            Ava = np.where(QVA0 > 0, QVA0 / np.where(core > 0, core, 1) ** (1 / rv), 1.0)
        P.update(L0=L0, K0=K0, dl=dl, dk=dk, Ava=Ava, Ltot=L0.sum(), Ktot=K0.sum())

        E0 = M[:NG, self.ROW]
        DS0 = QD0 - E0
        eta = (SIG_T + 1) / SIG_T
        he = E0 > 1e-9
        with np.errstate(divide="ignore", invalid="ignore"):
            xiE = np.where(he, np.where(he, E0, 1) ** (1 - eta), 0.0)
            xiD = DS0 ** (1 - eta)
            s = xiE + xiD
            xiE /= s
            xiD /= s
            theta = np.where(
                he, (np.where(he, E0 / QD0s, 1) ** (1 - eta) / np.where(he, xiE, 1)) ** (1 / eta), 1.0
            )
        P.update(E0=E0, eta=eta, xiE=xiE, xiD=xiD, theta=theta, has_e=he)

        P["phiL"] = M[:, self.LB] / M[:, self.LB].sum()
        P["phiK"] = M[:, self.KB] / M[:, self.KB].sum()
        P["FLrow"] = M[self.LB, self.ROW]
        P["FKrow"] = M[self.KB, self.ROW]

        inc0 = M[self.INST].sum(1)
        P["inc0"] = inc0
        P["out_sh"] = M[:, self.INST] / inc0
        P["from_row"] = M[self.INST, self.ROW].copy()

        HHc = self.HH
        CB = M[:NG, HHc].reshape(R, N, len(HHc)).transpose(1, 0, 2)
        CT = CB.sum(1)
        P["c_bud"] = CT.sum(0) / inc0[self.hh_s]
        P["beta"] = CT / CT.sum(0)
        cmask = (CB >= 0).all(1) & (CT > 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            e = np.where(cmask[:, None, :], CB, 0.0) ** (1 - rho)
            e = np.where(np.isfinite(e), e, 0.0)
            es = e.sum(1, keepdims=True)
            e = np.where(es > 0, e / es, 1.0 / R)
            Ac = np.where(cmask, (e**SIG_A).sum(1) ** (1 / (1 - SIG_A)), 1.0)
        c_sfix = np.divide(
            CB, CT[:, None, :], out=np.full_like(CB, 1.0 / R), where=np.abs(CT[:, None, :]) > 0
        )
        P.update(c_d=e, c_A=Ac, c_mask=cmask, c_sfix=c_sfix)

        P["G0"] = M[:NG, self.GOV[0] : self.GOV[-1] + 1]  # [g, 1+R]
        P["I0"] = M[:NG, self.CAP].copy()
        P["INV0"] = M[:NG, self.INV].copy()
        P["cap_pay_row"] = M[self.ROW, self.CAP]
        P["inv_pay_row"] = M[self.ROW, self.INV]
        self.P = P

    # -- Shutdown (corner solution) with complete accounting ----
    def set_shutdown(self, goods):
        """Shut down goods that have reached a corner with negative output:
        - supply is set to 0 and the price is fixed; the good is removed from the CES
          source weights of all buyers (the weights are rescaled to sum to one)
        - the fixed demand of government consumption (G0), fixed investment (I0) and
          inventories (INV0) is also moved to the other active supplying regions of
          the same product
        - if all supplying regions of a product are shut down and demand for the
          product remains, an error is raised at once
        - the good of the omitted equation (the last active good) is chosen again
        goods: iterable of goods indices. Applied cumulatively. set_shutdown([]) resets."""
        P = self.P
        if "_orig" not in P:
            P["_orig"] = {
                k: P[k].copy() for k in ("act", "i_d", "i_sfix", "c_d", "c_sfix", "G0", "I0", "INV0")
            }
            P["_orig"]["walras_idx"] = int(P["walras_idx"])
        for k, v in P["_orig"].items():
            P[k] = v.copy() if hasattr(v, "copy") else v
        goods = list(goods)  # check the indices
        for g in goods:
            if not isinstance(g, (int, np.integer)):
                raise ValueError(f"a shutdown index must be an integer: {g!r}")
            if g < 0 or g >= self.NG:
                raise ValueError(f"shutdown index out of range: {g} (allowed 0 to {self.NG - 1})")
        self.shut = set(int(g) for g in goods)
        if not self.shut:
            return
        R, N = self.R, self.N
        offs = np.zeros((N, R), bool)  # [product i, supplying region r]
        for g in self.shut:
            offs[g % N, g // N] = True
        act = P["act"].copy()
        act[list(self.shut)] = False
        # (1) Remove the CES / fixed-share source weights - if all supply is gone they stay 0 (no revival)
        for dk, sk in (("i_d", "i_sfix"), ("c_d", "c_sfix")):
            d = P[dk].copy()
            s = P[sk].copy()
            for i in range(N):
                for r in range(R):
                    if offs[i, r]:
                        d[i, r, :] = 0.0
                        s[i, r, :] = 0.0
            ds = d.sum(1, keepdims=True)
            ss = s.sum(1, keepdims=True)
            P[dk] = np.divide(d, ds, out=np.zeros_like(d), where=ds > 0)
            P[sk] = np.divide(s, ss, out=np.zeros_like(s), where=ss > 0)
        # (2) Reallocate fixed demand (G0, I0, INV0) to the active supplying regions of the same product, by benchmark output shares
        QD0 = P["QD0"]
        for i in range(N):
            shut_r = [r for r in range(R) if offs[i, r]]
            if not shut_r:
                continue
            alive = [r for r in range(R) if act[r * N + i]]
            gidx_shut = [r * N + i for r in shut_r]
            fixed_dem = (
                abs(float(P["G0"][gidx_shut, :].sum()))
                + abs(float(P["I0"][gidx_shut].sum()))
                + abs(float(P["INV0"][gidx_shut].sum()))
            )
            if not alive:
                # stop early on intermediate and consumption demand as well as fixed demand
                var_dem = float(P["aio"][i, :].sum()) + float(P["beta"][i, :].sum())
                if fixed_dem > 1e-6 or var_dem > 1e-12:
                    nm = self.codes[gidx_shut[0]] if self.codes else f"product {i}"
                    raise RuntimeError(
                        f"all supplying regions of product {i} ({nm} group) are shut down but "
                        f"intermediate, consumption or fixed demand remains (fixed {fixed_dem / 1e6:.2f} trillion won) - no corner solution"
                    )
                continue
            w = np.array([QD0[r * N + i] for r in alive], float)
            w = w / w.sum()
            for b in gidx_shut:
                for kk, r_ in enumerate(alive):
                    a_ = r_ * N + i
                    P["G0"][a_, :] += P["G0"][b, :] * w[kk]
                    P["I0"][a_] += P["I0"][b] * w[kk]
                    P["INV0"][a_] += P["INV0"][b] * w[kk]
                P["G0"][b, :] = 0.0
                P["I0"][b] = 0.0
                P["INV0"][b] = 0.0
        P["act"] = act
        if not act.any():
            raise RuntimeError("all goods are shut down - no solution")
        P["walras_idx"] = int(np.flatnonzero(act)[-1])  # (3) choose the omitted equation again

    # -- Multiplier on household payments to government (hh_govpay_mult; old name dtax_mult) --
    def set_dtax_mult(self, dm):
        """Apply or remove the multiplier on all payments from the household columns to
        the government rows.
        Direct taxes, social contributions and the D.4/D.7 flows received by government
        are scaled together. An experiment on direct taxes alone would need the split of
        direct taxes made when the SAM is built (a possible extension).
        dm: scalar or vector of length nh (5R). None or all ones restores the benchmark.
        Checks: finite and non-negative, dm * tau < 1 (tau = benchmark share of payments
        to government in household income)."""
        P = self.P
        if "_orig_tax" not in P:
            P["_orig_tax"] = dict(out_sh=P["out_sh"].copy(), c_bud=P["c_bud"].copy())
        P["out_sh"] = P["_orig_tax"]["out_sh"].copy()
        P["c_bud"] = P["_orig_tax"]["c_bud"].copy()
        if dm is None:
            return
        dm = np.broadcast_to(np.asarray(dm, float), (self.nh,)).copy()
        if not np.isfinite(dm).all() or (dm < 0).any():
            raise ValueError("hh_govpay_mult (dtax_mult) must be finite and non-negative.")
        if np.allclose(dm, 1.0):
            return
        O = P["_orig_tax"]["out_sh"]
        tau = np.array([O[self.GOV, self.nf + k].sum() for k in range(self.nh)])
        bad = np.where(dm * tau >= 1.0)[0]
        if len(bad):
            raise ValueError(
                f"hh_govpay_mult is too large: dm * tau >= 1 for households {bad[:4].tolist()} and possibly others - "
                f"payments to government would be 100% or more of income, so consumption and saving would be negative. "
                f"(largest tau {tau.max():.3f} -> upper limit of the multiplier {1 / tau.max():.2f})"
            )
        O2 = P["out_sh"]
        rest = np.ones(O2.shape[0], bool)
        rest[self.GOV] = False
        for k in range(self.nh):
            j = self.nf + k
            tau_j = tau[k]
            if tau_j <= 0 or tau_j >= 1:
                continue
            sc = (1.0 - dm[k] * tau_j) / (1.0 - tau_j)
            O2[self.GOV, j] *= dm[k]
            O2[rest, j] *= sc
            P["c_bud"][k] *= sc
        return

    # -- Standard form of the shock input -----------
    def _norm_shock(self, shock):
        shock = dict(shock or {})
        allowed = {"gov_trans", "tfp", "kscale", "hh_govpay_mult", "dtax_mult"}
        unknown = set(shock) - allowed
        if unknown:
            raise ValueError(f"shock key not supported: {sorted(unknown)} (allowed: {sorted(allowed)})")
        if "hh_govpay_mult" in shock and "dtax_mult" in shock:
            raise ValueError("hh_govpay_mult and dtax_mult cannot be given together.")
        out = {}
        try:
            out["gov_trans"] = np.broadcast_to(
                np.asarray(shock.get("gov_trans", 0.0), float), (self.nh,)
            ).copy()
        except ValueError:
            raise ValueError(
                f"wrong length of gov_trans - give a scalar or a vector of length {self.nh} (=5R)"
            )
        if not np.isfinite(out["gov_trans"]).all():
            raise ValueError("gov_trans must be finite (no NaN/Inf).")
        try:
            tfp = np.broadcast_to(np.asarray(shock.get("tfp", 1.0), float), (self.NG,)).copy()
        except ValueError:
            raise ValueError(
                f"wrong length of tfp - give a scalar or a vector of length {self.NG} (=33R)"
            )
        if not np.isfinite(tfp).all() or (tfp <= 0).any():
            raise ValueError("tfp must be finite and positive.")
        out["tfp"] = tfp
        ks = float(shock.get("kscale", 1.0))
        if not np.isfinite(ks) or ks <= 0:
            raise ValueError("kscale must be finite and positive.")
        out["kscale"] = ks
        dm = shock.get("hh_govpay_mult", None)
        if dm is None and "dtax_mult" in shock:
            dm = shock["dtax_mult"]
            if not self._warned_dtax_alias:
                print(
                    "  [note] 'dtax_mult' is the multiplier on all household payments to government"
                    " (not direct taxes only) - the new key 'hh_govpay_mult' is recommended"
                )
                self._warned_dtax_alias = True
        out["_govpay_mult"] = dm
        return out

    def solve_corner(self, shock=None, max_rounds=4, verbose=False, reset_shutdown=True, **kw):
        """solve(), and if negative output is found, shut the goods down and solve again
        (corners are handled one after another).
        reset_shutdown=True (default): scenarios are independent - the shutdown state
        left by an earlier shock is cleared. Set False only when a continuing corner
        path is intended.
        Every shutdown is followed by a new solve. If the problem is not settled within
        max_rounds, a RuntimeError is raised; a solution with negative output is not
        returned silently."""
        shock = shock or {}
        if reset_shutdown and getattr(self, "shut", None):
            self.set_shutdown([])
        shut = set(getattr(self, "shut", set()))
        for rnd in range(max_rounds + 1):
            sol, rep = self.solve(shock, verbose=False, **kw)
            QD = sol.x[self.NG + 1 :]
            neg = set(np.where(QD < -1e-4 * self.P["QD0s"])[0].tolist()) - shut
            # Corner detection comes before the feasibility result:
            # negative output of a small industry can pass the domain check (which uses the mean)
            if not neg:
                return sol, rep
            if rnd == max_rounds:
                nm = [self.codes[g] if self.codes else g for g in sorted(neg)]
                raise RuntimeError(
                    f"more than {max_rounds} shutdown rounds - negative output remains: {nm}"
                )
            shut |= neg
            if verbose:
                nm = [self.codes[g] if self.codes else g for g in sorted(neg)]
                print(f"    [shutdown round {rnd + 1}] {nm}")
            self.set_shutdown(shut)  # includes the reallocation of fixed demand
            kw.pop("x0", None)  # structure changed -> cold start
        raise RuntimeError("solve_corner ended abnormally")

    # -- Composite over R sources (CES; fixed-share fallback) ------
    def _multi_src(self, PD, Q, d, A, mask, sfix):
        R, N = self.R, self.N
        sa = SIG_A
        p = PD.reshape(R, N).T[:, :, None]
        with np.errstate(divide="ignore", invalid="ignore"):
            PC_ces = ((d**sa * p ** (1 - sa)).sum(1)) ** (1 / (1 - sa)) / A
        PC_fix = (sfix * p).sum(1)
        PC = np.where(mask, PC_ces, PC_fix)
        PC = np.where(
            np.isfinite(PC) & (PC > 0), PC, 1.0
        )  # safe value for a product with all supply shut down
        with np.errstate(divide="ignore", invalid="ignore"):
            Xces = Q[:, None, :] * (A ** (sa - 1))[:, None, :] * (d * PC[:, None, :] / p) ** sa
        X = np.where(mask[:, None, :], Xces, sfix * Q[:, None, :])
        return PC, X

    # -- Equilibrium residuals: unknowns [PD(NG), WK, QD(NG)]; WL=1 is the numeraire --
    def residuals(self, x, shock):
        P = self.P
        R, N, NG = self.R, self.N, self.NG
        PD = x[:NG]
        WK = x[NG]
        QD = x[NG + 1 :]
        WL = 1.0
        tfp = shock.get("tfp", 1.0)
        trans = shock.get("gov_trans", np.zeros(self.nh))
        sv = SIG_VA
        PVA = (1 / P["Ava"]) * (P["dl"] ** sv * WL ** (1 - sv) + P["dk"] ** sv * WK ** (1 - sv)) ** (
            1 / (1 - sv)
        )
        QDe = QD / tfp
        QVA = P["a_va"] * QDe
        Lq = QVA * P["Ava"] ** (sv - 1) * (P["dl"] * PVA / WL) ** sv
        Kq = QVA * P["Ava"] ** (sv - 1) * (P["dk"] * PVA / WK) ** sv

        Qint = P["aio"] * QDe[None, :]
        PCint, Xint = self._multi_src(PD, Qint, P["i_d"], P["i_A"], P["i_mask"], P["i_sfix"])
        unit_cost = (
            P["a_va"] * PVA + (P["aio"] * PCint).sum(0) + P["am"] * PWM + P["tax"].sum(0) + P["dep"]
        ) / tfp
        eta, tau = P["eta"], SIG_T
        with np.errstate(divide="ignore", invalid="ignore"):
            Pout = np.where(
                P["has_e"],
                (1 / P["theta"])
                * (
                    np.where(P["has_e"], P["xiE"], 1) ** (-tau) * PWE ** (1 + tau)
                    + P["xiD"] ** (-tau) * PD ** (1 + tau)
                )
                ** (1 / (1 + tau)),
                PD,
            )
            E = np.where(
                P["has_e"],
                QD
                * (P["theta"] ** eta * np.where(P["has_e"], P["xiE"], 1) * Pout / PWE)
                ** (1 / (1 - eta)),
                0.0,
            )
            DS = np.where(
                P["has_e"], QD * (P["theta"] ** eta * P["xiD"] * Pout / PD) ** (1 / (1 - eta)), QD
            )
        res_zp = np.where(P["act"], Pout - unit_cost, PD - 1.0)

        YL = WL * Lq.sum() + P["FLrow"]
        YK = WK * Kq.sum() + P["FKrow"]
        fac_to = P["phiL"] * YL + P["phiK"] * YK
        ns = len(self.INST)
        T = P["out_sh"][self.INST]
        b = fac_to[self.INST] + P["from_row"].copy()
        b[self.gv_s] += P["tax"] @ QDe
        b[self.hh_s] += trans
        Yin = np.linalg.solve(np.eye(ns) - T, b)

        Cbud = P["c_bud"] * Yin[self.hh_s]
        PCc, _ = self._multi_src(PD, np.ones((N, self.nh)), P["c_d"], P["c_A"], P["c_mask"], P["c_sfix"])
        Cq = P["beta"] * Cbud[None, :] / PCc
        _, Cx = self._multi_src(PD, Cq, P["c_d"], P["c_A"], P["c_mask"], P["c_sfix"])

        Gq = P["G0"]
        gov_val = (PD[:, None] * Gq).sum(0)
        gnon = P["out_sh"][:, self.gv_s] * Yin[None, self.gv_s]
        gtr = gnon[self.INST].sum(0) + gnon[self.ROW]
        pay_trans = np.zeros(self.ng)
        pay_trans[0] = trans.sum()
        Sgov = Yin[self.gv_s] - gov_val - gtr - pay_trans
        Shh = P["out_sh"][self.CAP, self.hh_s] * Yin[self.hh_s]
        Sfm = P["out_sh"][self.CAP, : self.nf] * Yin[: self.nf]
        dep_rev = (P["dep"] * QDe).sum()
        imports = (P["am"] * QDe).sum() * PWM
        i2r = (P["out_sh"][self.ROW] * Yin).sum()
        f2r = P["phiL"][self.ROW] * YL + P["phiK"][self.ROW] * YK
        SF = (
            imports
            + i2r
            + f2r
            + P["cap_pay_row"]
            + P["inv_pay_row"]
            - (PWE * E).sum()
            - P["from_row"].sum()
            - P["FLrow"]
            - P["FKrow"]
        )
        cap_in = dep_rev + Shh.sum() + Sfm.sum() + Sgov.sum() + SF
        inv_cost = (PD * P["INV0"]).sum() + P["inv_pay_row"]
        inv_bud = cap_in - P["cap_pay_row"] - inv_cost
        Pinv = (PD * P["I0"]).sum() / P["I0"].sum()
        Iq = P["I0"] * (inv_bud / (Pinv * P["I0"].sum()))

        dem = (Xint.sum(2) + Cx.sum(2)).T.reshape(NG)
        dem += Gq.sum(1) + Iq + P["INV0"]
        res_goods = np.where(P["act"], DS - dem, QD - 0.0)
        res_L = Lq.sum() - P["Ltot"]
        res_K = Kq.sum() - P["Ktot"] * shock.get("kscale", 1.0)
        wi = P["walras_idx"]  # the last active good
        self.cache = dict(
            PD=PD,
            WK=WK,
            QD=QD,
            Yin=Yin,
            E=E,
            DS=DS,
            Cbud=Cbud,
            PCc=PCc,
            SF=SF,
            walras=res_goods[wi],
            Pout=Pout,
            Lq=Lq,
            Kq=Kq,
            Iq=Iq,
            inv_real=inv_bud / Pinv,
            gdp_real=(P["a_va"] * QDe).sum(),
        )
        return np.concatenate([res_zp, np.delete(res_goods, wi), [res_L, res_K]])

    # -- Economic domain check after the solve --------
    def _domain_violations(self):
        """Check that the derived variables of the solution are not negative.
        Returns the list of violations (empty if the check passes)."""
        c = self.cache
        P = self.P
        eps = 1e-7 * max(float(P["QD0"].mean()), 1.0)
        v = []
        if not (c["WK"] > 0):
            v.append(f"WK={c['WK']:.3g}<=0")
        if (np.asarray(c["PD"])[P["act"]] <= 0).any():
            v.append("price of an active good PD<=0")
        qd_tol = 1e-7 * np.maximum(P["QD0s"], 1.0)  # tolerance by industry
        bad_qd = np.asarray(c["QD"])[P["act"]] < -qd_tol[P["act"]]
        if bad_qd.any():
            v.append(f"output of active goods QD<0 ({int(bad_qd.sum())} goods)")
        Yh = c["Yin"][self.hh_s]
        if (Yh < -eps).any():
            v.append(f"negative household income ({int((Yh < -eps).sum())} households)")
        if (c["Cbud"] < -eps).any():
            v.append(
                f"negative household consumption budget ({int((c['Cbud'] < -eps).sum())} households, "
                f"minimum {c['Cbud'].min() / 1e6:.2f} trillion won)"
            )
        for nm in ("Lq", "Kq", "E", "DS"):
            if (np.asarray(c[nm]) < -eps).any():
                v.append(f"{nm}<0")
        if (np.asarray(c["Iq"]) < -eps).any():
            v.append("investment quantity Iq<0")
        return v

    def _enforce_checks(self, rep):
        """Bring the domain of the derived economic variables into the feasibility
        check: the status is lowered if a violation is found.
        The omitted equation is checked by the common checker (check_square_system, walras_tol)."""
        issues = self._domain_violations()
        if issues:
            rep.issues = list(rep.issues) + issues  # keep the report consistent
            rep.n_bad_variables += len(issues)
        if issues and rep.feasible:
            rep.feasible = False
            rep.status_code = 5
            rep.status = (
                "Locally Infeasible - domain check of derived economic variables failed: "
                + "; ".join(issues[:3])
            )
            rep.bad_variables = list(rep.bad_variables) + [(s, float("nan")) for s in issues]
        return rep

    # -- Solve + feasibility check -------------------------------
    def eq_var_names(self):
        g = self.codes[: self.NG] if self.codes else [f"G{k}" for k in range(self.NG)]
        wi = self.P["walras_idx"]
        eq = (
            [f"ZP({s})" for s in g]
            + [f"DOM({s})" for k, s in enumerate(g) if k != wi]
            + ["LAB_market", "CAP_market"]
        )
        var = [f"PD({s})" for s in g] + ["PFk"] + [f"Z({s})" for s in g]
        return eq, var

    def _nrm(self):
        wi = self.P["walras_idx"]
        return np.concatenate(
            [np.ones(self.NG), np.delete(self.P["QD0s"], wi), [self.P["Ltot"], self.P["Ktot"]]]
        )

    def solve(
        self, shock=None, eq_tol=1e-8, verbose=True, title=None, x0=None, xtol=1e-11, walras_tol=1e-6
    ):
        shk = self._norm_shock(shock)
        self.set_dtax_mult(shk.pop("_govpay_mult"))
        P = self.P
        NG = self.NG
        scale = np.concatenate([np.ones(NG + 1), P["QD0s"]])  # avoid a zero denominator
        nrm = self._nrm()
        f = lambda z: self.residuals(z * scale, shk) / nrm
        if x0 is not None:  # warm start (for parameter sweeps)
            z0 = np.asarray(x0, float) / scale
            if not np.isfinite(z0).all():
                raise ValueError("warm start x0 has non-finite values - check the previous solution")
        else:
            z0 = np.ones(2 * NG + 1)
            z0[NG + 1 :] = P["QD0"] / P["QD0s"]  # output of inactive goods is 0
        t0 = time.time()
        r0 = f(z0)
        if np.isfinite(r0).all() and np.abs(r0).max() <= eq_tol:
            sol = types.SimpleNamespace(
                x=z0, success=True, fun=r0, message="initial point already feasible (no solve)"
            )
        else:
            sol = root(f, z0, method="hybr", options=dict(xtol=xtol, maxfev=400000))
        sol.time = time.time() - t0
        x = sol.x * scale
        r_scaled = self.residuals(x, shk) / nrm
        eq, var = self.eq_var_names()
        rep = check_square_system(
            x,
            r_scaled,
            lb=np.zeros_like(x),
            strict_lb=False,
            eq_names=eq,
            var_names=var,
            eq_tol=eq_tol,
            dom_tol=1e-4,
            walras=float(self.cache["walras"] / P["QD0"].mean()),
            walras_tol=walras_tol,  # omitted equation checked by the common checker
            solver_success=bool(sol.success),
            solver_message=str(sol.message),
        )
        rep = self._enforce_checks(rep)  # only the derived domain of this model
        if verbose:
            print_report(
                rep, title=title or f"CGE model R={self.R} ({2 * NG + 1:,} unknowns, {sol.time:.1f}s)"
            )
        sol.x = x
        return sol, rep

    # -- Check that the benchmark is reproduced (no solve) ---------
    def benchmark_x0(self):
        """Vector of variables at the benchmark equilibrium, x = [PD=1 (NG), WK=1, QD=QD0 (NG)].
        A subclass with a different layout of variables (a model with another closure)
        overrides this method, so that the vector has the length of that layout."""
        return np.concatenate([np.ones(self.NG), [1.0], self.P["QD0"]])

    def benchmark_report(self, verbose=True, walras_tol=1e-6, reset_shutdown=True):
        """Check that the benchmark equilibrium of the original SAM is reproduced.
        reset_shutdown=True (default): any remaining shutdown state is cleared; use False
        only to check the shutdown structure itself."""
        if reset_shutdown and getattr(self, "shut", None):
            self.set_shutdown([])
        self.set_dtax_mult(None)
        P = self.P
        NG = self.NG
        x0 = self.benchmark_x0()  # layout of variables of this model (closure)
        nrm = self._nrm()
        r = self.residuals(x0, self._norm_shock({})) / nrm
        eq, var = self.eq_var_names()
        rep = check_square_system(
            x0,
            r,
            lb=np.zeros_like(x0),
            strict_lb=False,
            eq_names=eq,
            var_names=var,
            eq_tol=1e-8,
            dom_tol=1e-4,
            walras=float(self.cache["walras"] / P["QD0"].mean()),
            walras_tol=walras_tol,
            solver_success=True,
            solver_message="benchmark evaluation (no solve)",
        )
        rep = self._enforce_checks(rep)
        if verbose:
            print_report(rep, title=f"Benchmark reproduction R={self.R}")
        return rep

    # -- Welfare (real consumption) by region and quintile -----------
    def welfare_table(self, base_cache, new_cache):
        P = self.P
        pi0 = np.prod(base_cache["PCc"] ** P["beta"], 0)
        pi1 = np.prod(new_cache["PCc"] ** P["beta"], 0)
        U0 = base_cache["Cbud"] / pi0
        U1 = new_cache["Cbud"] / pi1
        return ((U1 / U0 - 1) * 100).reshape(self.R, 5)  # [region, quintile] %


# -------------------------------------------------------------

# endregion

# region 4. Solve prices, output and income along the computation chain
# ----------------------------------------------------------------------------------------

# Equations of the CGE model with one region, written so that the solution can be followed step by step.
#
# State x = [PD (33 prices of domestic goods), WK (rate of return on capital), QD (33 outputs), e (exchange rate)].
# The wage is the numeraire. The parameters P are those calibrated from the SAM by FullModel.
# Amounts are in million won. The 16 monetary indicators in "metrics" are in
# trillion won. WK_pct reports the percentage change in the return on capital.
#
#   factor(w)            price of value added and demand for labor and capital per unit of output (CES)
#   revenue(p, e)        revenue per unit of output from domestic sales and exports (CET)
#   cost(w, e)           cost per unit of output other than domestic intermediate inputs
#   trade_coeff(p, e)    exports and domestic supply per unit of output
#   evaluate(x)          all equations at x: incomes, savings, foreign savings, investment budget,
#                        domestic real investment, goods markets and factor markets
#   snap(x)              evaluate(x) with the 17 indicators and the checks of the state
#   affine(p, w, e)      outputs and incomes for given prices: one linear system with 41 unknowns
#                        (32 goods markets, 8 income equations and the labor market)

# Institutions: enterprises, households Q1-Q5, central government, local governments.
INST = ["FIRM", "HH1", "HH2", "HH3", "HH4", "HH5", "GOV_C", "GOV_L"]
# The 17 indicators: domestic real investment, foreign savings, exports, real consumption of Q1-Q5,
# the change in the rate of return on capital (%), and the savings of the eight institutions.
METRICS = ["INV", "SF", "EXP"] + [f"C_Q{i}" for i in range(1, 6)] + ["WK_pct"] + INST


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


# The base case: 10 trillion won from the central government (-10) to Q1 households (+10), baseline closure.
def default_spec():
    return dict(
        id="A_base",
        sigma_VA=0.8,
        sigma_T=2.0,
        sigma_A=2.0,
        closure="base",
        policy_kind="transfer",
        net_transfer_trillion=[0, 10, 0, 0, 0, 0, -10, 0],
        T_trillion=10,
    )


class ChainModel:
    def __init__(self, sc, M, codes, policy=True):
        self.sc = copy.deepcopy(sc)
        self.policy = policy
        self.sv = float(sc["sigma_VA"])
        self.st = float(sc["sigma_T"])
        self.fs = sc["closure"] == "FS"
        global SIG_VA, SIG_T, SIG_A
        SIG_VA, SIG_T, SIG_A = self.sv, self.st, 2.0
        M = np.array(M, dtype=float)
        codes = list(codes)
        with contextlib.redirect_stdout(io.StringIO()):
            self.original = FullModel(M, codes=codes)
        self.M = M
        self.codes = codes
        self.P = P = copy.deepcopy(self.original.P)
        self.n = 33
        self.inst = np.arange(35, 43)
        self.H = P["out_sh"][self.inst].copy()
        self.r = P["out_sh"][45].copy()
        self.s = P["out_sh"][43].copy()
        self.c = P["c_bud"].copy()
        self.transfer = np.zeros(8)
        self.G = P["G0"].copy()
        self.tax = P["tax"].copy()
        if policy:
            kind = sc.get("policy_kind", "transfer")
            if kind == "transfer":
                self.transfer = np.asarray(sc["net_transfer_trillion"]) * 1e6
            elif kind == "government_consumption":
                g = 0 if sc["government"] == "GOV_C" else 1
                self.G[:, g] += float(sc["T_trillion"]) * 1e6 * P["G0"][:, g] / P["G0"][:, g].sum()
            elif kind == "production_tax":
                self.tax *= float(sc["production_tax_mult"])
            else:
                raise ValueError(kind)
        assert abs(self.transfer.sum()) < 1e-5
        self.A = P["aio"]
        self.bE = np.where(
            P["has_e"],
            np.where(P["has_e"], P["xiE"], 1.0) ** (-self.st) / P["theta"] ** (1 + self.st),
            0.0,
        )
        self.bD = np.where(P["has_e"], P["xiD"] ** (-self.st) / P["theta"] ** (1 + self.st), 1.0)
        self.sf0 = float(M[43, 45])
        self.scale = np.r_[np.ones(34), P["QD0s"], 1.0]
        self.norm = np.r_[
            np.ones(33),
            np.delete(P["QD0s"], P["walras_idx"]),
            P["Ltot"],
            P["Ktot"],
            max(abs(self.sf0), P["QD0"].mean()) if self.fs else 1.0,
        ]

    # State of the benchmark equilibrium: all prices 1, benchmark outputs.
    def anchor(self):
        return np.r_[np.ones(34), self.P["QD0"], 1.0]

    # Price of value added (va) and unit demand for labor (l) and capital (k) at the rate of return w.
    def factor(self, w):
        P = self.P
        s = self.sv
        va = (P["dl"] ** s + P["dk"] ** s * w ** (1 - s)) ** (1 / (1 - s)) / P["Ava"]
        l = P["a_va"] * P["Ava"] ** (s - 1) * (P["dl"] * va) ** s
        k = P["a_va"] * P["Ava"] ** (s - 1) * (P["dk"] * va / w) ** s
        return va, l, k

    # Revenue per unit of output, and its derivative with respect to the domestic price.
    def revenue(self, p, e):
        return (self.bE * e ** (1 + self.st) + self.bD * p ** (1 + self.st)) ** (1 / (1 + self.st))

    def derivative_revenue(self, p, e):
        return self.bD * p**self.st * self.revenue(p, e) ** (-self.st)

    # Value added, imported inputs, taxes and depreciation per unit of output.
    def cost(self, w, e):
        return self.P["a_va"] * self.factor(w)[0] + self.P["am"] * e + self.tax.sum(0) + self.P["dep"]

    # Price of output (po), exports (ec) and domestic supply (dc) per unit of output.
    def trade_coeff(self, p, e):
        P = self.P
        po = self.revenue(p, e)
        eta = P["eta"]
        ec = np.where(
            P["has_e"],
            (P["theta"] ** eta * np.where(P["has_e"], P["xiE"], 1) * po / e) ** (1 / (1 - eta)),
            0.0,
        )
        dc = np.where(P["has_e"], (P["theta"] ** eta * P["xiD"] * po / p) ** (1 / (1 - eta)), 1.0)
        return po, ec, dc

    # All equations at the state x. The results are kept in self.cache.
    def evaluate(self, x, y_override=None):
        P = self.P
        p = np.asarray(x[:33])
        w = float(x[33])
        q = np.asarray(x[34:67])
        e = float(x[67])
        va, l, k = self.factor(w)
        L = l * q
        K = k * q
        YL = L.sum() + P["FLrow"]
        YK = w * K.sum() + P["FKrow"]
        b = (P["phiL"] * YL + P["phiK"] * YK)[self.inst] + P["from_row"]
        b[6:] += self.tax @ q
        b[:6] += self.transfer[:6]
        y = np.linalg.solve(np.eye(8) - self.H, b) if y_override is None else np.asarray(y_override)
        pay = self.H * y[None, :]
        ext = self.r * y
        cb = self.c * y[1:6]
        savings = self.s * y
        savings[6:] = (
            y[6:] - (p[:, None] * self.G).sum(0) - pay[:, 6:].sum(0) - ext[6:] + self.transfer[6:]
        )
        po, ec, dc = self.trade_coeff(p, e)
        E = ec * q
        DS = dc * q
        foreign = dict(
            production_imports=e * P["am"] @ q,
            exports_negative=-e * E.sum(),
            institution_payments=ext.sum(),
            factor_payments=P["phiL"][45] * YL + P["phiK"][45] * YK,
            capital_external=P["cap_pay_row"],
            inventory_external=P["inv_pay_row"],
            institution_receipts_negative=-P["from_row"].sum(),
            factor_receipts_negative=-P["FLrow"] - P["FKrow"],
        )
        sf = sum(foreign.values())
        pinv = p @ P["I0"] / P["I0"].sum()
        funding = dict(
            depreciation=P["dep"] @ q,
            **dict(zip(INST, savings)),
            foreign_saving=sf,
            capital_external_negative=-P["cap_pay_row"],
            inventory_external_negative=-P["inv_pay_row"],
            inventory_domestic_negative=-p @ P["INV0"],
        )
        budget = sum(funding.values())
        inv = budget / pinv
        Iq = P["I0"] * inv / P["I0"].sum()
        cq = P["beta"] * cb[None, :] / p[:, None]
        goods = DS - self.A @ q - cq.sum(1) - self.G.sum(1) - P["INV0"] - Iq
        zp = po - self.A.T @ p - self.cost(w, e)
        rL = L.sum() - P["Ltot"]
        rK = K.sum() - P["Ktot"]
        rY = y - pay.sum(1) - b
        closure = sf - self.sf0 if self.fs else e - 1.0
        res = np.r_[zp, np.delete(goods, P["walras_idx"]), rL, rK, closure]
        creal = cb / np.prod(p[:, None] ** P["beta"], axis=0)
        metrics = dict(
            INV=inv / 1e6,
            SF=sf / 1e6,
            EXP=E.sum() / 1e6,
            **{f"C_Q{i + 1}": creal[i] / 1e6 for i in range(5)},
            WK_pct=100 * (w - 1),
            **dict(zip(INST, savings / 1e6)),
            e_trade=e,
        )
        domain = []
        for key, v in dict(
            PD=p, WK=[w], e=[e], QD=q, Yin=y, Cbud=cb, L=L, K=K, E=E, DS=DS, Iq=Iq
        ).items():
            if not np.isfinite(v).all() or np.min(v) < (
                -1e-3 if key not in ("PD", "WK", "e") else 1e-12
            ):
                domain.append(key)
        full = np.r_[zp, goods, rL, rK, rY, closure]
        norm = np.r_[
            np.ones(33), P["QD0s"], P["Ltot"], P["Ktot"], np.maximum(abs(P["inc0"]), 1), self.norm[-1]
        ]
        gaps = dict(
            income=float(abs(rY).max()),
            household=float(abs(y[1:6] - cb - savings[1:6] - pay[:, 1:6].sum(0) - ext[1:6]).max()),
            firm=float(abs(y[0] - savings[0] - pay[:, 0].sum() - ext[0])),
            government=float(
                abs(
                    y[6:]
                    - (p[:, None] * self.G).sum(0)
                    - pay[:, 6:].sum(0)
                    - ext[6:]
                    + self.transfer[6:]
                    - savings[6:]
                ).max()
            ),
            investment=float(abs(budget - pinv * inv)),
        )
        self.cache = dict(
            state=np.asarray(x),
            PD=p,
            WK=w,
            QD=q,
            Yin=y,
            PVA=va,
            Lq=L,
            Kq=K,
            E=E,
            DS=DS,
            Pout=po,
            Cbud=cb,
            household_real_consumption=creal,
            savings=savings,
            SF=sf,
            Pinv=pinv,
            investment_budget=budget,
            investment_funding=funding,
            foreign_saving=foreign,
            metrics=metrics,
            goods=goods,
            residual=res,
            full_residual=full,
            full_normalized=full / norm,
            accounting=gaps,
            domain=domain,
            YL=YL,
            YK=YK,
            capital_gap=rK,
            labor_gap=rL,
            active_unchanged=bool(np.array_equal(q > 1e-7 * P["QD0s"], P["act"])),
        )
        return res

    # The state x with its indicators and checks.
    def snap(self, x):
        self.evaluate(x)
        c = copy.deepcopy(self.cache)
        c["checks"] = dict(
            max_normalized_residual=float(abs(c["full_normalized"]).max()),
            max_accounting_million=max(c["accounting"].values()),
            domain=c["domain"],
            active_unchanged=c["active_unchanged"],
        )
        return c

    # For given prices p, w and e, the outputs and incomes that clear 32 goods markets and the labor market
    # and satisfy the 8 income equations. The capital market is not in this system.
    def affine(self, p, w, e):
        P = self.P
        va, l, k = self.factor(w)
        po, ec, dc = self.trade_coeff(p, e)
        Bq = np.outer(P["phiL"][self.inst], l) + np.outer(P["phiK"][self.inst], w * k)
        Bq[6:] += self.tax
        by = (P["phiL"] * P["FLrow"] + P["phiK"] * P["FKrow"])[self.inst] + P["from_row"]
        by[:6] += self.transfer[:6]
        sy = self.s.copy()
        sy[6:] = 1 - self.H[:, 6:].sum(0) - self.r[6:]
        sq = e * (P["am"] - ec) + P["phiL"][45] * l + P["phiK"][45] * w * k
        sfconst = (
            P["phiL"][45] * P["FLrow"]
            + P["phiK"][45] * P["FKrow"]
            + P["cap_pay_row"]
            + P["inv_pay_row"]
            - P["from_row"].sum()
            - P["FLrow"]
            - P["FKrow"]
        )
        pinv = p @ P["I0"] / P["I0"].sum()
        iq = (P["dep"] + sq) / pinv
        iy = (sy + self.r) / pinv
        ic = (
            self.transfer[6:].sum()
            - p @ self.G.sum(1)
            + sfconst
            - P["cap_pay_row"]
            - P["inv_pay_row"]
            - p @ P["INV0"]
        ) / pinv
        weights = P["I0"] / P["I0"].sum()
        cons = np.zeros((33, 8))
        cons[:, 1:6] = P["beta"] * self.c[None, :] / p[:, None]
        goods_q = np.diag(dc) - self.A - np.outer(weights, iq)
        goods_y = -cons - np.outer(weights, iy)
        goods_b = self.G.sum(1) + P["INV0"] + weights * ic
        keep = np.arange(33) != P["walras_idx"]
        mat = np.vstack(
            [
                np.c_[goods_q[keep], goods_y[keep]],
                np.c_[-Bq, np.eye(8) - self.H],
                np.r_[l, np.zeros(8)][None, :],
            ]
        )
        rhs = np.r_[goods_b[keep], by, P["Ltot"]]
        scale = np.r_[P["QD0s"], np.maximum(abs(P["inc0"]), 1)]
        norms = np.r_[P["QD0s"][keep], np.maximum(abs(P["inc0"]), 1), P["Ltot"]]
        aa = mat * scale[None, :] / norms[:, None]
        bb = rhs / norms
        zz = np.linalg.solve(aa, bb) * scale
        x = np.r_[p, w, zz[:33], e]
        return x, dict(
            matrix_normalized=aa,
            rhs_normalized=bb,
            unknown_scale=scale,
            condition=float(np.linalg.cond(aa)),
            rank=int(np.linalg.matrix_rank(aa)),
            Y_affine=zz[33:],
            INV_q=iq,
            INV_y=iy,
            INV_const=ic,
        )


# Computation chain: the equilibrium is found with linear algebra, elementary operations and bisection in one unknown.
#
#   prices(m, w, e)      the 33 prices of domestic goods that satisfy the zero-profit conditions at given w and e.
#                        The prices are enclosed in intervals that shrink until their width is at most 2e-13.
#                        No Newton step is used.
#   at(m, w, e)          prices(m, w, e), then outputs and incomes from one linear system (ChainModel.affine)
#   bracket(fn, label)   bisection for one unknown, from a change of sign found around 1
#   solve_chain_equilibrium(m, fixed_w=None)
#                        fixed_w = 1: State A. The rate of return on capital stays at 1,
#                        so the capital market need not clear.
#                        fixed_w = None: the rate of return on capital that clears the capital market is found by bisection.
#                        Under fixed foreign savings the exchange rate is found by an outer bisection.


class ChainFailure(RuntimeError):
    pass


# Step 1 of the chain: prices of domestic goods at a given rate of return on capital w and exchange rate e.
def prices(m, w, e):
    A = m.A.T
    diag = np.diag(A)
    off = A - np.diag(diag)
    c = m.cost(w, e)
    H0 = np.diag(m.derivative_revenue(np.ones(33), e)) - A
    try:
        v = np.linalg.solve(H0, np.ones(33))
    except np.linalg.LinAlgError:
        raise ChainFailure("price initial H singular")
    if np.min(v) <= 0:
        raise ChainFailure("price initial positive direction absent")
    v /= np.max(v)
    box = None
    for rad in [1e-5, 3e-5, 1e-4, 3e-4, 0.001, 0.003, 0.01, 0.03, 0.06, 0.1, 0.15, 0.25, 0.4, 0.6, 0.8]:
        low = 1 - rad * v
        high = 1 + rad * v
        fl = m.revenue(low, e) - A @ low - c
        fu = m.revenue(high, e) - A @ high - c
        dl = m.derivative_revenue(low, e) - diag
        if np.min(low) <= 0 or np.min(dl) <= 0 or np.max(fl) > 0 or np.min(fu) < 0:
            continue
        vv = np.linalg.solve(np.diag(dl) - off, np.ones(33))
        if np.min(vv) <= 0:
            continue
        contraction = float(np.max((off @ vv) / (dl * vv)))
        if contraction < 1:
            box = (
                low.copy(),
                high.copy(),
                contraction,
                float(np.max(fl)),
                float(np.min(fu)),
                float(np.min(dl)),
            )
            break
    if box is None:
        raise ChainFailure(f"certified price box absent w={w} e={e}")
    low, high, q, lower_slack, upper_slack, minder = box
    initial = np.stack([low, high])
    count = 0
    scalar_bisections = 0
    # Two independent sets of 33 scalar inversions are vectorized for arithmetic only.
    for sweep in range(1500):
        targets = np.stack([off @ low + c, off @ high + c])
        a = np.broadcast_to(low, (2, 33)).copy()
        b = np.broadcast_to(high, (2, 33)).copy()
        for it in range(80):
            mid = (a + b) / 2
            f = m.revenue(mid, e) - diag * mid - targets
            a = np.where(f <= 0, mid, a)
            b = np.where(f >= 0, mid, b)
            scalar_bisections += 66
            if np.max(b - a) <= 1.5e-15:
                break
        newlow = np.maximum(low, np.nextafter(a[0], -np.inf))
        newhigh = np.minimum(high, np.nextafter(b[1], np.inf))
        if np.any(newlow > newhigh):
            raise ChainFailure("price interval crossed")
        low, high = newlow, newhigh
        count = sweep + 1
        if np.max(high - low) <= 2e-13:
            break
    else:
        raise ChainFailure("price enclosure not converged")
    p = (low + high) / 2
    diagout = dict(
        implicit_dimension=33,
        algorithm="simultaneous scalar inverse intervals; monotone Jacobi enclosure",
        sweeps=count,
        scalar_bisection_evaluations=scalar_bisections,
        initial_box=initial,
        final_box=np.stack([low, high]),
        width=float(np.max(high - low)),
        weighted_contraction=q,
        initial_lower_F_max=lower_slack,
        initial_upper_F_min=upper_slack,
        min_scalar_derivative=minder,
        price_residual_max=float(abs(m.revenue(p, e) - A @ p - c).max()),
        formal_interval_arithmetic=False,
    )
    return p, diagout


# Bisection for one unknown x near 1 with fn(x) = 0.
def bracket(fn, label):
    values = {}
    fails = []
    traces = []

    def get(v):
        if v not in values:
            try:
                f, detail = fn(float(v))
                values[v] = (float(f), detail)
                traces.append(dict(x=v, value=float(f)))
            except Exception as ex:
                fails.append(dict(x=v, error=str(ex)))
                values[v] = None
        return values[v]

    get(1.0)
    pair = None
    for width in [0.0001, 0.0003, 0.001, 0.003, 0.01, 0.03, 0.08, 0.15, 0.3, 0.5]:
        get(1 - width)
        get(1 + width)
        good = sorted((x, a[0]) for x, a in values.items() if a is not None)
        for (a, fa), (b, fb) in zip(good, good[1:]):
            if fa * fb <= 0:
                pair = (a, b)
                break
        if pair:
            break
    if pair is None:
        raise ChainFailure(label + " no valid sign bracket " + str(fails))
    a, b = pair
    fa = get(a)[0]
    fb = get(b)[0]
    initial_pair = [a, b]
    steps = 0
    while b - a > 2e-13:
        mid = (a + b) / 2
        rec = get(mid)
        if rec is None:
            raise ChainFailure(label + " invalid interior point " + str(fails[-1]))
        fm = rec[0]
        if fa * fm <= 0:
            b = mid
            fb = fm
        else:
            a = mid
            fa = fm
        steps += 1
        if steps > 100:
            raise ChainFailure(label + " bisection limit")
    x = (a + b) / 2
    rec = get(x)
    if rec is None:
        raise ChainFailure(label + " invalid endpoint")
    return (
        x,
        rec[1],
        dict(
            name=label,
            initial_bracket=initial_pair,
            final_bracket=[a, b],
            final_width=b - a,
            endpoint_values=[fa, fb],
            iterations=steps,
            all_evaluations=traces,
            failed_evaluations=fails,
        ),
    )


# Steps 1 and 2 of the chain at given w and e: prices, then outputs and incomes.
def at(m, w, e):
    p, pdiag = prices(m, w, e)
    x, lin = m.affine(p, w, e)
    sn = m.snap(x)
    if sn["domain"] or not sn["active_unchanged"]:
        raise ChainFailure("quantity domain/active change " + str(sn["domain"]))
    if lin["rank"] != 41:
        raise ChainFailure("quantity matrix not rank41")
    sn["price_certificate"] = pdiag
    sn["affine"] = lin
    return sn


# Step 3 of the chain: the rate of return on capital (and, under fixed foreign savings, the exchange rate).
def solve_chain_equilibrium(m, fixed_w=None):
    start = time.perf_counter()
    all_cap = []

    def capital(e):
        if fixed_w is not None:
            return at(m, fixed_w, e)

        def fn(w):
            sn = at(m, w, e)
            return sn["capital_gap"] / m.P["Ktot"], sn

        w, sn, log = bracket(fn, "capital_given_e")
        log["e"] = e
        all_cap.append(log)
        sn["capital_bracket"] = log
        return sn

    if m.fs:

        def fn(e):
            sn = capital(e)
            return (sn["SF"] - m.sf0) / m.norm[-1], sn

        e, sn, log = bracket(fn, "foreign_saving_outer")
        sn["foreign_bracket"] = log
    else:
        sn = capital(1.0)
    sn["all_capital_brackets"] = all_cap
    sn["elapsed_seconds"] = time.perf_counter() - start
    sn["algorithm_dimensions"] = dict(
        price_implicit=33, conditional_linear=41, external_scalar=2 if m.fs else 1, fixed_w=fixed_w
    )
    sn["computed_utc"] = utc()
    return sn


# endregion

# region 5. Change the saving rule and the foreign savings closure
# ----------------------------------------------------------------------------------------

# The CGE model with switches for the household saving response and for the closure.
#
# The equations are those of FullModel for one region, with the elasticities fixed at the values of the paper.
# Derivatives are carried along with the values (class Jet), so the linear response of every variable
# to the transfer comes from the same code as the values.
#
#   DModel(P, closure, SF0, anchor_point)
#       closure 'base':  the exchange rate is fixed and foreign savings adjust.
#       closure 'FS':    foreign savings stay at SF0 and the exchange rate adjusts.
#       anchor_point:    incomes of the five household quintiles in the benchmark equilibrium of that closure.
#   evaluate(z, T_million, lS, lG) and linearize(z, T_million, lS, lG)
#       z:          33 prices, the rate of return on capital, 33 outputs, 8 incomes (and the exchange rate under 'FS').
#       T_million:  the transfer to Q1 households in million won.
#       lS = 1 keeps the saving response of households. lS = 0 blocks it: the net savings of every quintile stay
#       at their benchmark level and the consumption budget takes the difference.
#       lG = 1 keeps the response of household payments to the government. lG = 0 blocks it in the same way.
#
# All arithmetic is ordinary double-precision arithmetic.
# Importing the script does not start a simulation.


class Jet:
    __array_priority__ = 10000

    def __init__(self, v, d):
        self.v = np.asarray(v)
        self.d = np.asarray(d)

    @property
    def n(self):
        return self.d.shape[-1]

    def constant(self, x):
        if isinstance(x, Jet):
            return x
        v = np.asarray(x)
        return Jet(v, np.zeros(v.shape + (self.n,)))

    def __add__(self, b):
        b = self.constant(b)
        shape = np.broadcast_shapes(self.v.shape, b.v.shape)
        return Jet(
            self.v + b.v,
            np.broadcast_to(self.d, shape + (self.n,)) + np.broadcast_to(b.d, shape + (self.n,)),
        )

    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.v, -self.d)

    def __sub__(self, b):
        return self + -self.constant(b)

    def __rsub__(self, b):
        return self.constant(b) + -self

    def __mul__(self, b):
        b = self.constant(b)
        return Jet(self.v * b.v, self.d * b.v[..., None] + self.v[..., None] * b.d)

    __rmul__ = __mul__

    def __truediv__(self, b):
        b = self.constant(b)
        return Jet(self.v / b.v, (self.d - (self.v / b.v)[..., None] * b.d) / b.v[..., None])

    def __rtruediv__(self, b):
        return self.constant(b) / self

    def __pow__(self, p):
        return Jet(self.v**p, p * self.v[..., None] ** (p - 1) * self.d)

    def __getitem__(self, index):
        idx = index if isinstance(index, tuple) else (index,)
        return Jet(self.v[index], self.d[idx + (slice(None),)])

    def sum(self, axis=None):
        axes = tuple(range(self.v.ndim)) if axis is None else axis
        return Jet(self.v.sum(axis=axis), self.d.sum(axis=axes))


def left(A, x):
    return Jet(np.asarray(A) @ x.v, np.tensordot(A, x.d, axes=([-1], [0])))


def right(x, A):
    return Jet(x.v @ A, np.einsum("...kn,kj->...jn", x.d, A))


def select(mask, a, b):
    if not isinstance(a, Jet):
        a = b.constant(a)
    if not isinstance(b, Jet):
        b = a.constant(b)
    return Jet(np.where(mask, a.v, b.v), np.where(np.asarray(mask)[..., None], a.d, b.d))


def concat(xs):
    return Jet(
        np.concatenate([np.atleast_1d(x.v) for x in xs]),
        np.concatenate([x.d.reshape((x.v.size, x.n)) for x in xs], axis=0),
    )


class DModel:
    def __init__(self, P, closure, SF0, anchor_point):
        self.P = {k: np.asarray(v) for k, v in P.items()}
        self.closure = closure
        assert closure in ["base", "FS"]
        self.fs = closure == "FS"
        self.size = 76 if self.fs else 75
        assert SF0 is not None or not self.fs
        self.SF0 = float(SF0) if SF0 is not None else 0.0  # unused base closure scalar
        self.anchor = np.asarray(anchor_point, float)
        assert self.anchor.shape == (5,)
        p = self.P
        assert p["act"].shape == (33,) and p["act"].all() and int(p["walras_idx"]) == 32
        for prefix in ["i", "c"]:
            mask = p[prefix + "_mask"].astype(bool)
            d = p[prefix + "_d"][:, 0, :]
            A = p[prefix + "_A"]
            fixed = p[prefix + "_sfix"][:, 0, :]
            assert np.all(d[mask] == 1.0) and np.all(A[mask] == 1.0) and np.all(fixed[~mask] == 1.0), (
                "the composite over sources must have unit coefficients (one region)"
            )
        self.H = p["out_sh"][35:43]
        self.s = p["out_sh"][43, 1:6]
        self.gov = p["out_sh"][41:43, 1:6]
        self.r = p["out_sh"][45]
        self.b = np.asarray([math.fsum(p["beta"][:, h]) for h in range(5)])
        assert np.all(self.b > 0)
        self.a = p["dl"] ** (4.0 / 5.0)
        self.bk = p["dk"] ** (4.0 / 5.0)
        self.c = p["a_va"] / p["Ava"]
        self.has = p["has_e"].astype(bool)
        self.bD = p["xiD"] ** (-2) / p["theta"] ** 3
        self.bE = np.where(self.has, p["xiE"], 1.0) ** (-2) / p["theta"] ** 3
        self.embedG = np.zeros((8, 2))
        self.embedG[6, 0] = 1.0
        self.embedG[7, 1] = 1.0
        self.hh_to_inst = np.zeros((5, 8))
        self.hh_to_inst[:, 1:6] = np.eye(5)
        self.toHH1 = np.zeros(8)
        self.toHH1[1] = 1.0
        self.I0sum = float(p["I0"].sum())
        assert self.I0sum > 0
        self.col_scale = np.r_[
            np.ones(34),
            np.maximum(p["QD0s"], 1),
            np.maximum(abs(p["inc0"]), 1),
            [1.0] if self.fs else [],
        ]
        self.row_scale = np.r_[
            np.ones(33),
            p["QD0s"][:32],
            p["Ltot"],
            p["Ktot"],
            np.maximum(abs(p["inc0"]), 1),
            [max(abs(self.SF0), float(p["QD0"].mean()))] if self.fs else [],
        ]
        assert np.all(self.col_scale > 0) and np.all(self.row_scale > 0)
        self.variable_order = (
            [f"PD[{i}]" for i in range(33)]
            + ["WK"]
            + [f"QD[{i}]" for i in range(33)]
            + [f"Y[{i}]" for i in range(8)]
            + (["e"] if self.fs else [])
        )
        self.equation_order = (
            [f"ZP[{i}]" for i in range(33)]
            + [f"GOOD[{i}]" for i in range(32)]
            + ["L", "K"]
            + [f"FY[{i}]" for i in range(8)]
            + (["SF-SF0"] if self.fs else [])
        )

    def _jets(self, z, T_million, lS, lG, derivatives):
        assert lS in [0, 1] and lG in [0, 1]
        z = np.asarray(z)
        assert z.shape == (self.size,)
        n = self.size + 6 if derivatives else 0
        dz = np.zeros((self.size, n), dtype=np.result_type(z, float))
        if derivatives:
            dz[:, : self.size] = np.eye(self.size)
        Z = Jet(z, dz)
        dt = np.zeros(n)
        da = np.zeros((5, n))
        if derivatives:
            dt[self.size] = 1e6
            da[:, self.size + 1 :] = np.eye(5)
        T = Jet(T_million, dt)
        anchor = Jet(self.anchor, da)
        p = Z[:33]
        w = Z[33]
        q = Z[34:67]
        y = Z[67:75]
        e = Z[75] if self.fs else Z.constant(1.0)
        P = self.P
        r = w**0.2
        u = self.a + self.bk * r
        va = u**5 / P["Ava"]
        l = self.c * self.a * u**4
        k = self.c * self.bk * (self.a / r + self.bk) ** 4
        Lq = l * q
        Kq = k * q
        Rout = select(self.has, (self.bD * p**3 + self.bE * e**3) ** (1.0 / 3.0), p)
        d = select(self.has, self.bD * p**2 / Rout**2, 1.0)
        ex = select(self.has, self.bE * e**2 / Rout**2, 0.0)
        E = ex * q
        DS = d * q
        cost = P["a_va"] * va + left(P["aio"].T, p) + P["am"] * e + P["tax"].sum(0) + P["dep"]
        zp = Rout - cost
        YL = Lq.sum() + P["FLrow"]
        YK = w * Kq.sum() + P["FKrow"]
        income = (
            P["phiL"][35:43] * YL
            + P["phiK"][35:43] * YK
            + P["from_row"]
            + left(self.embedG, left(P["tax"], q))
            + self.toHH1 * T
        )
        deltaS = (lS - 1) * self.s * (y[1:6] - anchor)
        deltaG = (lG - 1) * self.gov * (y[None, 1:6] - anchor[None, :])
        FY = y - left(self.H, y) - income - left(self.embedG, deltaG.sum(axis=1))
        Cbud = P["c_bud"] * y[1:6] - (deltaS + deltaG.sum(axis=0)) / self.b
        Cx = P["beta"] * Cbud[None, :] / p[:, None]
        Shh = self.s * y[1:6] + deltaS
        Sfm = P["out_sh"][43, 0] * y[0]
        gov_value = left(P["G0"].T, p)
        Sgov = (
            y[6:8]
            - gov_value
            - (self.H[:, 6:8].sum(0) + self.r[6:8]) * y[6:8]
            - np.array([1.0, 0.0]) * T
        )
        imports = e * P["am"] * q
        exports = e * E
        i2r = left(self.r, y)
        f2r = P["phiL"][45] * YL + P["phiK"][45] * YK
        SF = (
            imports.sum()
            - exports.sum()
            + i2r
            + f2r
            + P["cap_pay_row"]
            + P["inv_pay_row"]
            - P["from_row"].sum()
            - P["FLrow"]
            - P["FKrow"]
        )
        dep = left(P["dep"], q)
        B = (
            dep
            + Shh.sum()
            + Sfm
            + Sgov.sum()
            + SF
            - P["cap_pay_row"]
            - left(P["INV0"], p)
            - P["inv_pay_row"]
        )
        Pinv = left(P["I0"], p) / self.I0sum
        I = B / Pinv
        Iq = P["I0"] * I / self.I0sum
        Xint = P["aio"] * q[None, :]
        goods = DS - left(P["aio"], q) - Cx.sum(axis=1) - P["G0"].sum(1) - Iq - P["INV0"]
        L = Lq.sum() - P["Ltot"]
        K = Kq.sum() - P["Ktot"]
        residual = concat([zp, goods[:32], L, K, FY] + ([SF - self.SF0] if self.fs else []))
        payments = self.H * y[None, :] + right(left(self.embedG, deltaG), self.hh_to_inst)
        cache = {
            "PD": p,
            "WK": w,
            "QD": q,
            "Yin": y,
            "e": e,
            "PVA": va,
            "Lunit": l,
            "Kunit": k,
            "Lq": Lq,
            "Kq": Kq,
            "YL": YL,
            "YK": YK,
            "Pout": Rout,
            "E": E,
            "DS": DS,
            "Cbud": Cbud,
            "Cx": Cx,
            "household_real_consumption": Cx.sum(axis=0),
            "Shh": Shh,
            "Sfm": Sfm,
            "Sgov": Sgov,
            "gov_value": gov_value,
            "DeltaS": deltaS,
            "DeltaG": deltaG,
            "gov_payments": self.gov * y[None, 1:6] + deltaG,
            "institution_payments": payments,
            "institution_external": self.r * y,
            "imports_value": imports,
            "exports_value": exports,
            "SF": SF,
            "i2r": i2r,
            "f2r": f2r,
            "dep_rev": dep,
            "investment_budget_B": B,
            "Pinv": Pinv,
            "inv_real": I,
            "Iq": Iq,
            "Xint": Xint,
            "res_zp": zp,
            "res_goods": goods,
            "res_L": L,
            "res_K": K,
            "res_Y": FY,
            "gdp_real": left(P["a_va"], q),
            "consumption_nominal": self.b * Cbud,
        }
        return residual, cache

    def evaluate(self, z, T_million, lambdaS, lambdaG, include_checks=True):
        F, c = self._jets(z, T_million, lambdaS, lambdaG, False)
        values = {k: v.v for k, v in c.items()}
        out = {"F_raw": F.v, "F_all_goods": values["res_goods"], "FY": values["res_Y"], "cache": values}
        if include_checks:
            out.update(domain_margins=self.domain(values), accounting=self.accounting(values, T_million))
        return out

    def postprocess(self, z, T_million, lambdaS, lambdaG):
        return self.evaluate(z, T_million, lambdaS, lambdaG)["cache"]

    def linearize(self, z, T_million, lambdaS, lambdaG):
        F, c = self._jets(z, T_million, lambdaS, lambdaG, True)
        requested = [
            "investment_budget_B",
            "Pinv",
            "inv_real",
            "Yin",
            "household_real_consumption",
            "Cbud",
            "consumption_nominal",
            "Shh",
            "Sfm",
            "Sgov",
            "gov_payments",
            "DeltaS",
            "DeltaG",
            "gov_value",
            "SF",
            "WK",
            "e",
            "PD",
            "QD",
            "E",
            "DS",
            "Iq",
            "gdp_real",
            "imports_value",
            "exports_value",
        ]
        return {
            "F_raw": F.v,
            "J_z_raw": F.d[:, : self.size],
            "F_Ttrillion_raw": F.d[:, self.size],
            "J_anchor_raw": F.d[:, self.size + 1 :],
            "output_values": {k: c[k].v for k in requested},
            "output_partial_z": {k: c[k].d[..., : self.size] for k in requested},
            "output_partial_Ttrillion": {k: c[k].d[..., self.size] for k in requested},
            "variable_order": self.variable_order,
            "equation_order": self.equation_order,
        }

    def domain(self, c):
        # Numerical tolerances mirror the original source, strict margins also saved.
        P = self.P
        eps = 1e-7 * max(float(P["QD0"].mean()), 1.0)
        margins = {
            "price": float(np.min(c["PD"])),
            "WK": float(c["WK"]),
            "e": float(c["e"]),
            "QD": float(np.min(c["QD"])),
            "HH_income": float(np.min(c["Yin"][1:6])),
            "Cbud": float(np.min(c["Cbud"])),
        }
        for name in ["Lq", "Kq", "E", "DS", "Iq"]:
            margins[name] = float(np.min(c[name]))
        violations = []
        if min(margins[k] for k in ["price", "WK", "e"]) <= 0:
            violations.append("nonpositive_price_WK_e")
        if np.any(c["QD"] < -1e-7 * np.maximum(P["QD0s"], 1)):
            violations.append("negative_QD")
        for k in ["HH_income", "Cbud", "Lq", "Kq", "E", "DS", "Iq"]:
            if margins[k] < -eps:
                violations.append(k)
        return {
            "margins": margins,
            "violations": violations,
            "original_numerical_epsilon": eps,
            "no_extra_firm_or_government_income_constraint": True,
        }

    def accounting(self, c, T_million):
        P = self.P
        y = c["Yin"]
        pay = c["institution_payments"]
        ext = c["institution_external"]
        C = c["consumption_nominal"]
        receipts = (
            P["phiL"][35:43] * c["YL"]
            + P["phiK"][35:43] * c["YK"]
            + P["from_row"]
            + self.embedG @ (P["tax"] @ c["QD"])
            + self.toHH1 * T_million
            + pay.sum(1)
        )
        spending = pay.sum(0) + ext
        spending[0] += c["Sfm"]
        spending[1:6] += c["Shh"] + C
        spending[6:8] += c["Sgov"] + c["gov_value"] + np.array([T_million, 0.0])
        residual = receipts - spending
        den = np.maximum(1, np.maximum(abs(receipts), abs(spending)))
        gamma = 1 - self.b * P["c_bud"] - self.s - self.H[:, 1:6].sum(0) - self.r[1:6]
        budget_identity = self.b * (c["Cbud"] - P["c_bud"] * y[1:6]) + c["DeltaS"] + c["DeltaG"].sum(0)
        return {
            "receipts": receipts,
            "spending": spending,
            "residual": residual,
            "relative_denominator": den,
            "relative": abs(residual) / den,
            "passed": bool(np.all(abs(residual) <= 1.0) and np.all(abs(residual) / den <= 1e-10)),
            "gamma_candidate": gamma,
            "gamma_times_Y": gamma * y[1:6],
            "household_expected_residual": gamma * y[1:6] - c["res_Y"][1:6],
            "incremental_budget_identity": budget_identity,
            "two_sided_DeltaG_same_array": True,
            "exact_gamma_certificate": "requires exact original atom sums; gamma_candidate is floating diagnostic",
        }


# Solution of the model with the switches for the saving response and the closure.


def make_model(P, closure, SF0, anchor, weights=None):
    m = DModel(P, closure, SF0, anchor)
    if weights is not None:  # replace the vector of policy receipts only
        w = np.asarray(weights, float)
        assert len(w) == 5 and abs(w.sum() - 1) < 1e-15
        m.toHH1 = np.r_[0.0, w, 0.0, 0.0]
    return m


def responses(m, lin):
    """Linear response: J dz = -F_T; total derivative of an output o = (do/dz) dz + do/dT, with partial derivatives do/dz and do/dT."""
    J = lin["J_z_raw"] * m.col_scale[None, :] / m.row_scale[:, None]
    b = -lin["F_Ttrillion_raw"] / m.row_scale
    dy = np.linalg.solve(J, b)
    dz = m.col_scale * dy
    out = {
        k: np.tensordot(v, dz, axes=([-1], [0])) + lin["output_partial_Ttrillion"][k]
        for k, v in lin["output_partial_z"].items()
    }
    return dz, out


def newton_solve(m, T_million, lS, lG, seed, tol=1e-12, maxit=60):
    """Scaled full Newton method with a line search that keeps prices positive; target max|F/row_scale| <= 1e-12."""
    z = np.asarray(seed, float).copy()
    for it in range(maxit):
        lin = m.linearize(z, T_million, lS, lG)
        f = lin["F_raw"] / m.row_scale
        norm = float(np.max(abs(f)))
        if not np.isfinite(norm):
            raise FloatingPointError("nonfinite residual")
        if norm <= tol:
            return z, dict(iterations=it, max_scaled=norm)
        J = lin["J_z_raw"] * m.col_scale[None, :] / m.row_scale[:, None]
        step = m.col_scale * np.linalg.solve(J, -f)
        alpha = 1.0
        for trial in range(60):
            zz = z + alpha * step
            if np.min(zz[:34]) > 0 and (not m.fs or zz[-1] > 0):
                new = float(np.max(abs(m.evaluate(zz, T_million, lS, lG, False)["F_raw"] / m.row_scale)))
                if np.isfinite(new) and (new <= tol or new < (1 - 1e-4 * alpha) * norm):
                    break
            alpha *= 0.5
        else:
            raise RuntimeError("line search failed")
        if np.array_equal(zz, z):
            raise RuntimeError("stagnation")
        z = zz
    raise RuntimeError(f"Newton not converged: {norm}")


def checked_state(m, z, T_million, lS, lG):
    """Evaluation of the original equations, accounting and domain checks, and total derivatives. Pass criteria: scaled residuals of the solved system and the omitted goods-market equation within 1e-8, accounting check, domain check."""
    val = m.evaluate(z, T_million, lS, lG)
    lin = m.linearize(z, T_million, lS, lG)
    dz, d = responses(m, lin)
    compact = val["F_raw"] / m.row_scale
    omitted = float(val["F_all_goods"][32] / m.P["QD0"].mean())
    passed = bool(
        np.max(abs(compact)) <= 1e-8
        and abs(omitted) <= 1e-8
        and not val["domain_margins"]["violations"]
        and val["accounting"]["passed"]
    )
    if not passed:
        raise RuntimeError(
            f"snapshot check failed: {np.max(abs(compact))}, {omitted}, {val['domain_margins']['violations']}, {val['accounting']['passed']}"
        )
    return dict(cache=val["cache"], d=d, dz=dz, max_scaled=float(np.max(abs(compact))), omitted=omitted)


def benchmark_equilibria(P, SF0):
    """Equilibrium without the policy (T = 0) under the two closures: starting from the benchmark solution of the core model, the original equations are solved again, and the household incomes of that equilibrium are used as the anchor when the household saving response is switched off
    (the anchor is the household income in the exact T = 0 equilibrium of each closure)."""
    out = {}
    for closure in ("base", "FS"):
        m = DModel(P, closure, SF0, np.zeros(5))
        z0 = np.r_[np.ones(34), P["QD0"], P["inc0"], [1.0] if closure == "FS" else []]
        z, info = newton_solve(m, 0, 1, 1, z0)
        out[closure] = dict(z=z, anchor=z[68:73].copy(), info=info)
    return out


# endregion

# region 6. Path P1 and the choice of the omitted equation
# ----------------------------------------------------------------------------------------

# Contribution of path P1 when the omitted goods-market equation is changed.


def residuals_ext(m, xe, shock):
    P = m.P
    R, N, NG = m.R, m.N, m.NG
    n0 = 2 * NG + 1
    PD = xe[:NG]
    WK = xe[NG]
    QD = xe[NG + 1 : n0]
    Yin = xe[n0:]
    WL = 1.0
    tfp = shock.get("tfp", 1.0)
    trans = shock.get("gov_trans", np.zeros(m.nh))
    sv = SIG_VA
    PVA = (1 / P["Ava"]) * (P["dl"] ** sv * WL ** (1 - sv) + P["dk"] ** sv * WK ** (1 - sv)) ** (
        1 / (1 - sv)
    )
    QDe = QD / tfp
    QVA = P["a_va"] * QDe
    Lq = QVA * P["Ava"] ** (sv - 1) * (P["dl"] * PVA / WL) ** sv
    Kq = QVA * P["Ava"] ** (sv - 1) * (P["dk"] * PVA / WK) ** sv
    Qint = P["aio"] * QDe[None, :]
    PCint, Xint = m._multi_src(PD, Qint, P["i_d"], P["i_A"], P["i_mask"], P["i_sfix"])
    unit_cost = (
        P["a_va"] * PVA + (P["aio"] * PCint).sum(0) + P["am"] * PWM + P["tax"].sum(0) + P["dep"]
    ) / tfp
    eta, tau = P["eta"], SIG_T
    with np.errstate(divide="ignore", invalid="ignore"):
        Pout = np.where(
            P["has_e"],
            (1 / P["theta"])
            * (
                np.where(P["has_e"], P["xiE"], 1) ** (-tau) * PWE ** (1 + tau)
                + P["xiD"] ** (-tau) * PD ** (1 + tau)
            )
            ** (1 / (1 + tau)),
            PD,
        )
        E = np.where(
            P["has_e"],
            QD * (P["theta"] ** eta * np.where(P["has_e"], P["xiE"], 1) * Pout / PWE) ** (1 / (1 - eta)),
            0.0,
        )
        DS = np.where(P["has_e"], QD * (P["theta"] ** eta * P["xiD"] * Pout / PD) ** (1 / (1 - eta)), QD)
    res_zp = np.where(P["act"], Pout - unit_cost, PD - 1.0)

    YL = WL * Lq.sum() + P["FLrow"]
    YK = WK * Kq.sum() + P["FKrow"]
    fac_to = P["phiL"] * YL + P["phiK"] * YK
    ns = len(m.INST)
    T = P["out_sh"][m.INST]
    b = fac_to[m.INST] + P["from_row"].copy()
    b[m.gv_s] += P["tax"] @ QDe
    b[m.hh_s] += trans
    res_Y = Yin - (T @ Yin + b)  # the income block is written out as equations

    Cbud = P["c_bud"] * Yin[m.hh_s]
    PCc, _ = m._multi_src(PD, np.ones((N, m.nh)), P["c_d"], P["c_A"], P["c_mask"], P["c_sfix"])
    Cq = P["beta"] * Cbud[None, :] / PCc
    _, Cx = m._multi_src(PD, Cq, P["c_d"], P["c_A"], P["c_mask"], P["c_sfix"])
    Gq = P["G0"]
    gov_val = (PD[:, None] * Gq).sum(0)
    gnon = P["out_sh"][:, m.gv_s] * Yin[None, m.gv_s]
    gtr = gnon[m.INST].sum(0) + gnon[m.ROW]
    pay_trans = np.zeros(m.ng)
    pay_trans[0] = trans.sum()
    Sgov = Yin[m.gv_s] - gov_val - gtr - pay_trans
    Shh = P["out_sh"][m.CAP, m.hh_s] * Yin[m.hh_s]
    Sfm = P["out_sh"][m.CAP, : m.nf] * Yin[: m.nf]
    dep_rev = (P["dep"] * QDe).sum()
    imports = (P["am"] * QDe).sum() * PWM
    i2r = (P["out_sh"][m.ROW] * Yin).sum()
    f2r = P["phiL"][m.ROW] * YL + P["phiK"][m.ROW] * YK
    SF = (
        imports
        + i2r
        + f2r
        + P["cap_pay_row"]
        + P["inv_pay_row"]
        - (PWE * E).sum()
        - P["from_row"].sum()
        - P["FLrow"]
        - P["FKrow"]
    )
    cap_in = dep_rev + Shh.sum() + Sfm.sum() + Sgov.sum() + SF
    inv_cost = (PD * P["INV0"]).sum() + P["inv_pay_row"]
    inv_bud = cap_in - P["cap_pay_row"] - inv_cost
    Pinv = (PD * P["I0"]).sum() / P["I0"].sum()
    Iq = P["I0"] * (inv_bud / (Pinv * P["I0"].sum()))
    dem = (Xint.sum(2) + Cx.sum(2)).T.reshape(NG)
    dem += Gq.sum(1) + Iq + P["INV0"]
    res_goods = np.where(P["act"], DS - dem, QD - 0.0)
    res_L = Lq.sum() - P["Ltot"]
    res_K = Kq.sum() - P["Ktot"] * shock.get("kscale", 1.0)
    wi = P["walras_idx"]
    aux = dict(
        gdp_real=(P["a_va"] * QDe).sum(),
        Cbud=Cbud,
        Creal=Cbud / PCc.mean(0),
        Iq=Iq.sum(),
        inv_real=inv_bud / Pinv,
        E=E.sum(),
        SF=SF,
        Sgov=Sgov,
        Shh=Shh,
        WK=WK,
    )
    return np.concatenate([res_zp, np.delete(res_goods, wi), [res_L, res_K], res_Y]), aux


def jac(fun, x, h):
    return np.column_stack(
        [
            (fun(x + np.eye(len(x))[i] * h) - fun(x - np.eye(len(x))[i] * h)) / (2 * h)
            for i in range(len(x))
        ]
    )


def all_res(m, x, T):
    sh = {"gov_trans": np.array([T * 1e6, 0, 0, 0, 0])}
    m.P["walras_idx"] = 32
    f, a = residuals_ext(m, x, sh)
    m.P["walras_idx"] = 0
    alt, _ = residuals_ext(m, x, sh)
    m.P["walras_idx"] = 32
    return np.r_[f[:33], np.r_[f[33:65], alt[64]], f[65:]], a


def mask_for(omitted):
    # Reference row order is retained; replace the omitted row by missing commodity32.
    mask = np.zeros((75, 75), bool)
    mr = list(range(67))
    mc = list(range(67))
    ir = list(range(67, 75))
    ic = ir.copy()
    if omitted >= 68:
        k = omitted - 1
        mr.append(k)
        mc.append(k)
        ir.remove(k)
        ic.remove(k)
    mask[np.ix_(mr, mc)] = True
    mask[np.ix_(ir, ic)] = True
    return mask


def stage(B, g, a, n=11):
    v = g.copy()
    out = []
    for k in range(n):
        out.append(float(a @ v))
        v = B @ v
    return out


def p1(B, g, a, omitted):
    if omitted in (68, 69):
        return None
    return float(a[67] * B[67, 33] * B[33, 68] * g[68])


def path_correction(B0, g0, B, g, a):
    old = [a[67], B0[67, 33], B0[33, 68], g0[68]]
    new = [a[67], B[67, 33], B[33, 68], g[68]]
    return math.prod(old) + sum(
        math.prod(new[:j]) * (new[j] - old[j]) * math.prod(old[j + 1 :]) for j in range(4)
    )


def p1_by_omitted_equation(M, codes, omitted):
    m = FullModel(M, codes=codes)
    P = m.P
    x0 = np.r_[np.ones(34), P["QD0"], P["inc0"]]
    scale = np.r_[np.ones(34), P["QD0s"], np.maximum(abs(P["inc0"]), 1)]
    nrm = np.r_[np.ones(33), P["QD0s"], P["Ltot"], P["Ktot"], np.maximum(abs(P["inc0"]), 1)]
    F = lambda z: all_res(m, x0 + scale * z, 0)[0] / nrm
    J = jac(F, np.zeros(75), 1e-5)
    Jh = jac(F, np.zeros(75), 5e-6)
    b = (all_res(m, x0, 10)[0] - all_res(m, x0, -10)[0]) / 2 / nrm
    a = jac(
        lambda z: np.array([all_res(m, x0 + scale * z, 0)[1]["inv_real"] / 1e6]), np.zeros(75), 1e-5
    )[0]
    direct = (all_res(m, x0, 10)[1]["inv_real"] - all_res(m, x0, -10)[1]["inv_real"]) / 2 / 1e6
    ref = 65
    keep = np.delete(np.arange(76), ref)
    J0 = J[keep]
    b0 = b[keep]
    D0 = J0 * mask_for(ref)
    H = np.linalg.inv(D0)
    B0 = np.eye(75) - H @ J0
    g0 = -H @ b0
    z0 = -np.linalg.solve(J0, b0)
    C0 = stage(B0, g0, a)
    names = (
        [f"price equation {i + 1:02}" for i in range(33)]
        + [f"goods market {i + 1:02}" for i in range(33)]
        + ["labor market", "capital market"]
        + ["income of enterprises"]
        + [f"income of Q{i} households" for i in range(1, 6)]
        + ["income of central government", "income of local governments"]
    )
    rows = []
    details = []
    Z = []
    rankrows = []
    Bs = []
    gs = []
    for omit in omitted:
        kk = np.delete(np.arange(76), omit)
        sv = np.linalg.svd(J[kk], compute_uv=False)
        rankrows.append(
            {
                "omitted": omit,
                "name": names[omit],
                "relative_smallest_singular": float(sv[-1] / sv[0]),
                "full_rank": bool(sv[-1] / sv[0] > 1e-9),
            }
        )
        if omit in (66, 67):
            continue
        Jr = J0.copy()
        br = b0.copy()
        if omit != ref:
            at = int(np.flatnonzero(keep == omit)[0])
            Jr[at] = J[ref]
            br[at] = b[ref]
        Dr = Jr * mask_for(omit)
        delta = Dr - D0
        if omit == ref:
            Hi = H.copy()
            rank = 0
            lowerr = 0.0
            smallcond = 1.0
        else:
            er = np.eye(75)[:, at]
            if omit < 68:
                U = er[:, None]
                V = delta[at][None, :]
            else:
                col = delta[:, at].copy()
                col[at] = 0
                U = np.column_stack([er, col])
                V = np.vstack([delta[at], np.eye(75)[at]])
            lowerr = float(np.max(abs(delta - U @ V)))
            K = np.eye(U.shape[1]) + V @ H @ U
            Hi = H - H @ U @ np.linalg.solve(K, V @ H)
            rank = U.shape[1]
            smallcond = float(np.linalg.cond(K))
        B = np.eye(75) - Hi @ Jr
        g = -Hi @ br
        # Comparison branch only: independently rebuild and invert full target block.
        Bd = np.eye(75) - np.linalg.solve(Dr, Jr)
        gd = -np.linalg.solve(Dr, br)
        cf = []
        powers0 = [np.linalg.matrix_power(B0, j) for j in range(11)]
        powers = [np.linalg.matrix_power(B, j) for j in range(11)]
        for k in range(11):
            correction = powers[k] @ (g - g0)
            for j in range(k):
                correction += powers[k - 1 - j] @ (B - B0) @ powers0[j] @ g0
            cf.append(float(C0[k] + a @ correction))
        cd = stage(Bd, gd, a)
        pr = p1(Bd, gd, a, omit)
        pf = None if pr is None else path_correction(B0, g0, B, g, a)
        zz = -np.linalg.solve(Jr, br)
        total = float(a @ zz)
        rho = float(max(abs(np.linalg.eigvals(B))))
        halfz = -np.linalg.solve(Jh[kk], b[kk])
        row = {
            "omitted": omit,
            "name": names[omit],
            "update_rank": rank,
            "P1_formula": pf,
            "P1_direct": pr,
            "P1_error": None if pr is None else abs(pf - pr),
            "P1_defined": pr is not None,
            "rho": rho,
            "series_converges": rho < 1,
            "linear_endogenous_INV": total,
            "full_response_gap": float(max(abs(zz - z0))),
            "J_halfstep_state_gap": float(max(abs(halfz - zz))),
            "low_rank_representation_error": lowerr,
            "update_small_matrix_condition": smallcond,
            "inverse_update_max_error": float(np.max(abs(Hi @ Dr - np.eye(75)))),
            "C0_C10_max_error": max(abs(x - y) for x, y in zip(cf, cd)),
        }
        row["passed"] = bool(
            (pr is None or row["P1_error"] <= 1e-7)
            and all(abs(x - y) <= max(1e-7, abs(y) * 1e-8) for x, y in zip(cf, cd))
        )
        row["all_original_linear_residual"] = float(max(abs(J @ zz + b)))
        row["low_rank_identity_pass"] = bool(lowerr <= 1e-12 * max(1, float(np.max(abs(Dr)))))
        row["inverse_identity_pass"] = bool(row["inverse_update_max_error"] <= 1e-7)
        row["state_invariance_pass"] = bool(
            row["full_response_gap"] <= 1e-7 and row["all_original_linear_residual"] <= 1e-7
        )
        row["jacobian_step_pass"] = bool(row["J_halfstep_state_gap"] <= 1e-7)
        row["formula_value_pass"] = row["passed"]
        row["passed"] = bool(
            row["passed"]
            and row["low_rank_identity_pass"]
            and row["inverse_identity_pass"]
            and row["state_invariance_pass"]
            and row["jacobian_step_pass"]
        )
        rows.append(row)
        details.append(
            {
                "row": row,
                "C_formula": cf,
                "C_direct": cd,
                "remaining_after_C10": total - sum(cf),
                "arrival_contributions": (a * zz).tolist(),
                "linear_state_change_scaled": zz.tolist(),
            }
        )
        Z.append(cf + [total - sum(cf)] + list(a * zz))
        Bs.append(B)
        gs.append(g)
    return dict(
        rows=rows,
        direct_policy_INV=float(direct),
        linear_endogenous_INV=float(a @ z0),
        linear_total_INV=float(a @ z0) + float(direct),
    )


# endregion

# region 7. Run the economic experiments and compare the two solutions
# ----------------------------------------------------------------------------------------

# The five steps of the replication. All five steps use the embedded benchmark SAM.
#
# Units: the SAM is in million won. Results are reported in trillion won (1 trillion won = 1e6 million won).
# The policy is a transfer of 10 trillion won from the central government to Q1 households, with no new financing.

TRANSFER = np.array([10.0, 0, 0, 0, 0]) * 1e6  # 10 trillion won to Q1 households, in million won
HH1, CAPITAL_ACCOUNT = 36, 43  # positions of Q1 households and of the capital account in the SAM
OTHER, REAL_ESTATE = 65, 57  # goods-market equations of industry 33 (Other) and 25 (Real estate)


def _quiet(fn, *a, **k):
    """Call fn without the text that the model prints while it is calibrated."""
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def saving_share_q1(M):
    """Net savings of Q1 households divided by their total receipts, from the SAM alone."""
    return float(M[CAPITAL_ACCOUNT, HH1] / M[HH1, :].sum())


def solve_full_model(M, codes):
    """Step 2. Calibrate the CGE model to the SAM and solve it for the policy, starting from the benchmark only."""
    model = _quiet(FullModel, M, codes=codes)
    sol, rep = model.solve(shock={"gov_trans": TRANSFER}, verbose=False, xtol=1e-11)
    return dict(
        x=sol.x,
        success=bool(sol.success),
        nfev=int(getattr(sol, "nfev", 0)),
        status_code=int(rep.status_code),
        status=str(rep.status),
        max_scaled_residual=float(rep.max_scaled_residual),
        walras_residual=float(rep.walras_residual),
    )


def solve_chain(M, codes):
    """Step 3. Computation chain: benchmark equilibrium, State A (rate of return on capital kept at its benchmark
    level, so the capital market need not clear) and policy equilibrium. The solution of the full model is not used."""
    sc = default_spec()
    m0 = ChainModel(sc, M, codes, policy=False)
    m = ChainModel(sc, M, codes, policy=True)
    base = at(m0, 1.0, 1.0)
    fixed = solve_chain_equilibrium(m, fixed_w=1.0)
    result = solve_chain_equilibrium(m)
    return dict(model=m, base=base, fixed=fixed, result=result)


def compare_chain_and_full_model(ch, full):
    """The 17 indicators and the state variables of the chain and of the full model, with the limits of the paper's
    check (1e-6 trillion won for 16 amounts, 1e-6 percentage points for the change in the
    rate of return on capital, and 1e-8 for the scaled state variables)."""
    m, base, fixed, result = ch["model"], ch["base"], ch["fixed"], ch["result"]
    snap = m.snap(
        np.r_[full["x"], 1.0]
    )  # the solution of the full model, written in the same indicators
    errors = {k: float(abs(result["metrics"][k] - snap["metrics"][k])) for k in METRICS}
    rel = float(np.max(abs((np.array(result["state"]) - np.array(snap["state"])) / m.scale)))
    first = float(fixed["metrics"]["INV"] - base["metrics"]["INV"])
    second = float(result["metrics"]["INV"] - fixed["metrics"]["INV"])
    total = float(result["metrics"]["INV"] - base["metrics"]["INV"])
    return dict(
        full=snap,
        metric_errors=errors,
        max_metric_error=max(errors.values()),
        state_normalized_max=rel,
        passed=bool(max(errors.values()) <= 1e-6 and rel <= 1e-8),
        first=first,
        second=second,
        total=total,
        sum_gap=abs(first + second - total),
        total_full_model=float(snap["metrics"]["INV"] - base["metrics"]["INV"]),
        q1_saving_change=float(snap["metrics"]["HH1"] - base["metrics"]["HH1"]),
    )


def compare_settings(M, codes):
    """Step 4. Solve the model again under two closures and with the household saving response kept or blocked.

    closure 'base': the exchange rate is fixed and foreign savings adjust. closure 'FS': foreign savings are fixed
    and the exchange rate adjusts. lS = 1 keeps the saving response of households; lS = 0 blocks it for all five
    quintiles (net savings stay at the level of the benchmark of that closure and the consumption budget takes the
    difference). lG = 1 keeps the response of household payments to the government in all four cases.
    The transfer is raised from 0 to 10 trillion won in 100 steps and the model is solved at every step."""
    m0 = _quiet(FullModel, M, codes=codes)
    m1 = _quiet(
        FullModel, M, codes=codes
    )  # benchmark foreign savings, from the residuals at the benchmark
    x0 = np.concatenate([np.ones(m1.NG), [1.0], m1.P["QD0"]])
    FullModel.residuals(m1, x0, m1._norm_shock({}))
    SF0 = float(m1.cache["SF"])
    P = {k: v for k, v in m0.P.items() if not k.startswith("_")}
    base = benchmark_equilibria(P, SF0)
    SC = 1e6
    KS = range(101)

    def solve_curve(closure, lS, lG, weights=None):
        anchor = base[closure]["anchor"]
        m = make_model(P, closure, SF0, anchor, weights)
        z = base[closure]["z"].copy()
        rows = []
        prior = None
        for k in KS:
            T = 100000 * k
            if k > 0:
                seed = z + prior * 0.1 if prior is not None else z
                try:
                    z, info = newton_solve(m, T, lS, lG, seed)
                except Exception:
                    z, info = newton_solve(m, T, lS, lG, z)
            s = checked_state(m, z, T, lS, lG)
            prior = s["dz"]
            rows.append(s)
        return m, rows

    out = {}
    for closure in ("base", "FS"):
        for lS in (1, 0):
            rows = solve_curve(closure, lS, 1)[1]
            c0, c10 = rows[0]["cache"], rows[100]["cache"]
            out[(closure, lS)] = dict(
                change=float((c10["inv_real"] - c0["inv_real"]) / SC),
                linear=10 * float(rows[0]["d"]["inv_real"]) / SC,
                max_scaled_residual=max(r["max_scaled"] for r in rows),
                max_omitted_market=max(abs(r["omitted"]) for r in rows),
            )
    return out


def compare_path_contributions(M, codes):
    """Step 5. Contribution of path P1 (income of Q1 households -> rate of return on capital -> income of
    enterprises -> domestic real investment) when the omitted goods-market equation is that of industry 33 (Other)
    or that of industry 25 (Real estate). The grouping of the variables is the same in both cases.
    These are linear responses around the benchmark equilibrium, for a transfer of 10 trillion won."""
    r = _quiet(p1_by_omitted_equation, M, codes, (OTHER, REAL_ESTATE))
    rows = {row["omitted"]: row for row in r["rows"]}
    a, b = rows[OTHER], rows[REAL_ESTATE]
    return dict(
        other=a,
        real_estate=b,
        direct_policy=r["direct_policy_INV"],
        linear_endogenous=r["linear_endogenous_INV"],
        linear_total=r["linear_total_INV"],
        same_total=bool(a["state_invariance_pass"] and b["state_invariance_pass"]),
        all_checks=bool(a["passed"] and b["passed"]),
        sign_differs=bool(a["P1_direct"] * b["P1_direct"] < 0),
    )


# endregion

# region 8. Compare with the published precision of each table entry
# ----------------------------------------------------------------------------------------

# Compare the calculated values with the values printed in the paper.
#
# The values of the paper are read from PAPER_ROWS after the calculation is finished.
# They are not used in any calculation.


def shown(s):
    """A printed value and half a unit of its last printed digit."""
    s = s.replace(",", "").replace("\u2212", "-")
    return float(s), 0.5 * 10.0 ** -(len(s.split(".")[1]) if "." in s else 0)


def decimals(s):
    return len(s.split(".")[1]) if "." in s else 0


def read_expected():
    rows = list(csv.DictReader(io.StringIO(PAPER_ROWS.strip())))
    need = ["id", "item", "paper_value", "unit", "table"]
    if not rows or any(k not in rows[0] for k in need):
        raise ValueError(f"PAPER_ROWS: the columns must be {', '.join(need)}.")
    return rows


def compare_reported_values(expected, calculated):
    """One line for each expected value. A value passes when it differs from the printed value by at most half a
    unit of the last printed digit (the rule of the table check of the full replication package)."""
    out = []
    for r in expected:
        if r["id"] not in calculated:
            raise ValueError(f'PAPER_ROWS: no calculated value for the id "{r["id"]}".')
        try:
            x, h = shown(r["paper_value"])
        except ValueError:
            raise ValueError(
                f'PAPER_ROWS: the paper value "{r["paper_value"]}" of "{r["id"]}" is not a number.'
            )
        v = float(calculated[r["id"]])
        ok = abs(v - x) <= h * 1.000001 + 1e-15 * abs(x)
        out.append(
            dict(
                id=r["id"],
                item=r["item"],
                table=r["table"],
                unit=r["unit"],
                paper_value=r["paper_value"],
                calculated_value=repr(v),
                difference=repr(v - x),
                tolerance=repr(h),
                check="PASS" if ok else "FAIL",
                shown=f"{v:+.{decimals(r['paper_value'])}f}"
                if r["paper_value"][0] in "+-\u2212"
                else f"{v:.{decimals(r['paper_value'])}f}",
            )
        )
    return out


# endregion

# region 9. Driver and output files
# ----------------------------------------------------------------------------------------


def new_directory(requested):
    """Create a fresh results directory without modifying any previous run."""
    for number in range(1, 10000):
        candidate = requested if number == 1 else requested.with_name(f"{requested.name}_{number}")
        try:
            candidate.mkdir(parents=True)
        except FileExistsError:
            continue
        return candidate
    raise FileExistsError("Choose another output directory with --out.")


def arguments():
    parser = argparse.ArgumentParser(
        description="Reproduce the main CGE results from the embedded 2020 Korean benchmark SAM."
    )
    parser.add_argument(
        "--export-sam",
        action="store_true",
        help="Also write the input matrix and English account labels as two CSV files.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent / "glassbox_results",
        help="Results directory. A suffix is added if it already exists.",
    )
    return parser.parse_args()


GROUPS = [
    ("Benchmark SAM and base case", ["saving_share_q1", "q1_saving_change"]),
    (
        "Computation chain: domestic real investment",
        [
            "inv_benchmark",
            "inv_state_a",
            "inv_policy",
            "fixed_price_effect",
            "price_adjustment_effect",
            "total_change",
        ],
    ),
    (
        "Closures and household saving response: change in domestic real investment",
        ["base_maintained", "base_blocked", "fs_maintained", "fs_blocked"],
    ),
    (
        "Path P1: contribution to domestic real investment (linear response)",
        ["p1_other", "p1_real_estate"],
    ),
]


def main():
    args = arguments()
    t0 = time.time()
    try:
        directory = new_directory(args.out.expanduser())
    except OSError as exc:
        raise SystemExit(
            f"Cannot create the results folder: {exc}\nChoose a writable folder with --out."
        )
    summary_file = directory / "summary.csv"
    check_file = directory / "checks.txt"

    def stop(message):
        text = "STOPPED. " + message + "\nNo result was compared with the paper."
        print(text)
        check_file.write_text(text + "\n", encoding="utf-8")
        raise SystemExit(1)

    print("Replication of the main results\n")
    print("[1/5] Reading the embedded benchmark SAM")
    try:
        codes, M = read_sam()
        sam = check_sam(codes, M)
    except (ValueError, csv.Error) as ex:
        stop(str(ex))
    print(f"      {sam['accounts']} accounts (million won). Input verified against the benchmark.")
    if args.export_sam:
        export_sam(directory, M)
        print("      Exported benchmark_sam.csv and accounts.csv for inspection.")
    step = ""
    try:
        step = "[2/5] Solving the CGE model"
        print(step)
        full = solve_full_model(M, codes)
        if not full["success"]:
            raise RuntimeError("the solver did not find the policy equilibrium of the full model")
        step = "[3/5] Solving the computation chain"
        print(step)
        ch = solve_chain(M, codes)
        cmp_ = compare_chain_and_full_model(ch, full)
        step = "[4/5] Comparing saving responses and closures"
        print(step)
        st = compare_settings(M, codes)
        step = "[5/5] Comparing path contributions"
        print(step)
        pc = compare_path_contributions(M, codes)
    except Exception as ex:  # a calculation that fails is reported and ends the run
        stop(f"The calculation failed in step {step}.\n  {type(ex).__name__}: {ex}")

    base, fixed, result = ch["base"], ch["fixed"], ch["result"]
    calculated = dict(
        saving_share_q1=saving_share_q1(M),
        q1_saving_change=cmp_["q1_saving_change"],
        inv_benchmark=base["metrics"]["INV"],
        inv_state_a=fixed["metrics"]["INV"],
        inv_policy=cmp_["full"]["metrics"]["INV"],
        fixed_price_effect=cmp_["first"],
        price_adjustment_effect=cmp_["second"],
        total_change=cmp_["total_full_model"],
        base_maintained=st[("base", 1)]["change"],
        base_blocked=st[("base", 0)]["change"],
        fs_maintained=st[("FS", 1)]["change"],
        fs_blocked=st[("FS", 0)]["change"],
        p1_other=pc["other"]["P1_direct"],
        p1_real_estate=pc["real_estate"]["P1_direct"],
    )

    # The values of the paper are read only now, after every calculation is finished.
    try:
        rows = compare_reported_values(read_expected(), calculated)
    except (OSError, ValueError) as ex:
        stop(str(ex))
    by_id = {r["id"]: r for r in rows}
    listed = [i for _, ids in GROUPS for i in ids]
    if len(rows) != len(listed) or sorted(listed) != sorted(by_id):
        stop("PAPER_ROWS must hold exactly these ids: " + ", ".join(listed))

    width = max(len(r["item"]) for r in rows) + 4
    lines = ["", f"{'':{width}}{'Table':<15}{'Paper':>13}{'Calculated':>14}{'Difference':>12}   Check"]
    for title, ids in GROUPS:
        lines.append(title)
        for i in ids:
            r = by_id[i]
            lines.append(
                f"  {r['item']:{width - 2}}{r['table']:<15}{r['paper_value']:>13}{r['shown']:>14}{float(r['difference']):>+12.1e}   {r['check']}"
            )
    lines += [
        "",
        "Unit: trillion won (the first line is a share). Difference = calculated value minus the value printed in the paper;",
        "a value passes when the difference is at most half a unit of the last printed digit.",
        "",
    ]

    # Checks of the calculation itself (they do not use the values of the paper).
    c1 = cmp_["passed"]
    c2 = cmp_["sum_gap"] <= 1e-9 * max(1, abs(cmp_["total"]))
    c3 = pc["same_total"] and pc["all_checks"] and pc["sign_differs"]
    c4 = all(v["max_scaled_residual"] <= 1e-8 and v["max_omitted_market"] <= 1e-8 for v in st.values())
    ok = lambda b: "PASS" if b else "FAIL"
    money_error = max(e for k, e in cmp_["metric_errors"].items() if k != "WK_pct")
    rate_error = cmp_["metric_errors"]["WK_pct"]
    lines += [
        "Checks of the calculation",
        f"  {'Computation chain vs. full model':{width + 52}}{ok(c1)}",
        f"      16 amounts: largest gap {money_error:.1e} trillion won. Capital return: {rate_error:.1e} percentage points.",
        f"      Limits: 1e-06 in each unit. Scaled state variables: {cmp_['state_normalized_max']:.1e} (limit 1e-08)",
        f"  {'Fixed-price effect + price-adjustment effect = total change':{width + 52}}{ok(c2)}",
        f"      {cmp_['first']:.6f} + {cmp_['second']:.6f} = {cmp_['total']:.6f} trillion won",
        f"  {'Four model settings: the equations and the omitted goods market hold':{width + 52}}{ok(c4)}",
        f"  {'Path P1: same total linear response, opposite sign of the P1 contribution':{width + 52}}{ok(c3)}",
        f"      total linear response of investment through the model: {pc['other']['linear_endogenous_INV']:+.4f} (Other) and "
        f"{pc['real_estate']['linear_endogenous_INV']:+.4f} (Real estate) trillion won",
        f"      P1 contribution: {pc['other']['P1_direct']:+.4f} (Other) and {pc['real_estate']['P1_direct']:+.4f} (Real estate) trillion won",
        "",
        "Linear response and actual change (base case, 10 trillion won)",
        f"  Linear response around the benchmark equilibrium: {pc['linear_total']:+.4f} trillion won "
        f"(direct {pc['direct_policy']:+.4f}, through the model {pc['linear_endogenous']:+.4f})",
        f"  Actual change after the model is solved again:    {cmp_['total_full_model']:+.4f} trillion won",
        "",
    ]
    failed = [r for r in rows if r["check"] != "PASS"]
    all_ok = not failed and c1 and c2 and c3 and c4
    if all_ok:
        lines += ["All selected results match the paper within the stated tolerances."]
    else:
        lines += ["NOT ALL RESULTS MATCH."]
        for r in failed:
            lines.append(
                f"  {r['item']} ({r['table']}): paper {r['paper_value']}, calculated {r['calculated_value']}, "
                f"difference {float(r['difference']):+.3e}, tolerance {float(r['tolerance']):.1e}"
            )
        for name, good in (
            ("Computation chain vs. full model", c1),
            ("Sum of the two effects", c2),
            ("Four model settings", c4),
            ("Path P1", c3),
        ):
            if not good:
                lines.append(f"  Check of the calculation failed: {name}")
    print("\n".join(lines))

    with open(summary_file, "w", encoding="utf-8-sig", newline="") as f:
        cols = [
            "item",
            "table",
            "unit",
            "paper_value",
            "calculated_value",
            "difference",
            "tolerance",
            "check",
        ]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows([by_id[i] for i in listed])
    detail = [
        "Replication of the main results: checks",
        "",
        f"Python {sys.version.split()[0]}, numpy {np.__version__}, scipy {scipy.__version__}",
        "",
        "Benchmark SAM",
        f"  source: embedded benchmark SAM; accounts: {sam['accounts']}; unit: million won",
        f"  SHA-256 of the codes and values: {sam['values_sha256']} (the benchmark SAM of the paper)",
        f"  largest difference between the row total and the column total of an account: {sam['largest_row_column_gap_won']:.0f} won "
        f"({sam['accounts_with_gap']} accounts differ; the values are used as read)",
        "",
        "Full model, base case",
        f"  solver: success {full['success']}, function evaluations {full['nfev']}",
        f"  model status {full['status_code']}: {full['status']}; largest scaled residual {full['max_scaled_residual']:.3e}; "
        f"omitted goods market {full['walras_residual']:.3e}",
        f"  largest scaled residual of the equations at the solution: {cmp_['full']['checks']['max_normalized_residual']:.3e}",
        f"  largest accounting gap: {cmp_['full']['checks']['max_accounting_million']:.3e} million won",
        "",
        "Computation chain",
        f"  benchmark equilibrium: largest scaled residual {base['checks']['max_normalized_residual']:.3e}",
        f"  State A: price equations {fixed['price_certificate']['price_residual_max']:.3e}, labor market {fixed['labor_gap']:.3e}, "
        f"capital-market gap {fixed['capital_gap'] / 1e6:.6f} trillion won (not cleared in State A by definition)",
        f"  policy equilibrium: largest scaled residual {result['checks']['max_normalized_residual']:.3e}; "
        f"rate of return on capital {100 * (result['WK'] - 1):+.6f} %",
        "  The 17 indicators at each stage (trillion won; WK_pct is the change in the rate of return on capital in %):",
        f"    {'':8}{'benchmark':>18}{'State A':>18}{'policy (chain)':>18}{'policy (full model)':>21}{'chain - full':>14}",
    ]
    for k in METRICS:
        detail.append(
            f"    {k:8}{base['metrics'][k]:>18.9f}{fixed['metrics'][k]:>18.9f}{result['metrics'][k]:>18.9f}"
            f"{cmp_['full']['metrics'][k]:>21.9f}{result['metrics'][k] - cmp_['full']['metrics'][k]:>14.1e}"
        )
    detail.append(
        "    INV domestic real investment; SF foreign savings; EXP exports; C_Q1..C_Q5 real consumption of the five quintiles;"
    )
    detail.append(
        "    FIRM, HH1..HH5, GOV_C, GOV_L savings of enterprises, the five quintiles, central government and local governments."
    )
    detail += [
        f"  largest gap (16 amounts): {money_error:.3e} trillion won; capital return: {rate_error:.3e} percentage points (limit 1e-06 each); scaled state variables: "
        f"{cmp_['state_normalized_max']:.3e} (limit 1e-08): {ok(c1)}",
        f"  decomposition: {cmp_['first']!r} + {cmp_['second']!r} = {cmp_['total']!r}; gap {cmp_['sum_gap']:.3e}: {ok(c2)}",
        "",
        "Four model settings (transfer raised from 0 to 10 trillion won in 100 steps)",
    ]
    for (cl, ls), v in st.items():
        detail.append(
            f"  closure {'baseline' if cl == 'base' else 'fixed foreign savings'}, saving response {'maintained' if ls else 'blocked'}: "
            f"change {v['change']!r}; linear forecast {v['linear']!r}; largest scaled residual {v['max_scaled_residual']:.3e}; "
            f"omitted goods market {v['max_omitted_market']:.3e}"
        )
    detail += [
        f"  limits: 1e-08 for the scaled residuals and for the omitted goods market: {ok(c4)}",
        "",
        "Path P1 (linear responses around the benchmark equilibrium, 10 trillion won)",
    ]
    for label, r in (("Other", pc["other"]), ("Real estate", pc["real_estate"])):
        detail.append(
            f"  omitted goods-market equation: {label} ({r['name']}): P1 {r['P1_direct']!r}; by the update formula {float(r['P1_formula'])!r}; "
            f"total linear response through the model {r['linear_endogenous_INV']!r}; largest difference of the state from the "
            f"reference case {r['full_response_gap']:.3e} (limit 1e-07); all checks of this case: {ok(r['passed'])}"
        )
    detail += [
        f"  same total linear response: {ok(pc['same_total'])}; sign of P1 differs: {ok(pc['sign_differs'])}",
        "  Only these two omitted equations are calculated here. The other cases are in the full replication package.",
        "",
    ]
    check_file.write_text(
        "\n".join(detail + ["Results compared with the paper"] + lines) + "\n", encoding="utf-8"
    )
    destination = (
        str(directory)
        .encode(sys.stdout.encoding or "utf-8", errors="backslashreplace")
        .decode(sys.stdout.encoding or "utf-8")
    )
    print(f"\nResults: {destination}  ({time.time() - t0:.1f} seconds)")
    print("See summary.csv for the paper comparison and checks.txt for the detailed calculations.")
    raise SystemExit(0 if all_ok else 1)


# endregion

# region 10. Inputs: the benchmark SAM, 2020, in million won
# ----------------------------------------------------------------------------------------

# Position in this list determines the order of BOTH rows and columns.
# The first column of the account list uses KOR for the national region.
# Row i of the matrix receives payments from each column j.
ACCOUNT_LABELS = (
    ("KOR_00", "Agriculture"),
    ("KOR_01", "Mining"),
    ("KOR_02", "Food"),
    ("KOR_03", "Textile"),
    ("KOR_04", "WoodPaperPrint"),
    ("KOR_05", "CoalPetroleum"),
    ("KOR_06", "Chemicals"),
    ("KOR_07", "NonmetalMinerals"),
    ("KOR_08", "PrimaryMetals"),
    ("KOR_09", "FabricatedMetals"),
    ("KOR_10", "ComputerElectronics"),
    ("KOR_11", "ElectricalEquip"),
    ("KOR_12", "Machinery"),
    ("KOR_13", "TransportEquip"),
    ("KOR_14", "OtherManufacturing"),
    ("KOR_15", "IndustrialServices"),
    ("KOR_16", "ElectricityGasSteam"),
    ("KOR_17", "WaterWasteServices"),
    ("KOR_18", "Construction"),
    ("KOR_19", "TradeServices"),
    ("KOR_20", "TransportServices"),
    ("KOR_21", "FoodAccommodation"),
    ("KOR_22", "ICTMedia"),
    ("KOR_23", "FinanceInsurance"),
    ("KOR_24", "RealEstate"),
    ("KOR_25", "ProfessionalScience"),
    ("KOR_26", "BusinessSupport"),
    ("KOR_27", "PublicAdminDefense"),
    ("KOR_28", "Education"),
    ("KOR_29", "HealthSocialWelfare"),
    ("KOR_30", "ArtsSportsRecreation"),
    ("KOR_31", "OtherServices"),
    ("KOR_32", "Other"),
    ("LAB", "Labor"),
    ("CAP", "Capital"),
    ("FIRM_KOR", "Enterprises"),
    ("HH_KOR_Q1", "Households Q1"),
    ("HH_KOR_Q2", "Households Q2"),
    ("HH_KOR_Q3", "Households Q3"),
    ("HH_KOR_Q4", "Households Q4"),
    ("HH_KOR_Q5", "Households Q5"),
    ("GOV_C", "Central government (with social security funds)"),
    ("GOV_KOR", "Local governments"),
    ("IDT", "Capital account (savings and investment)"),
    ("INV", "Inventories"),
    ("EXT", "Rest of the world"),
)

# 46 rows, 46 columns. Each line is one full row of the benchmark SAM.
BENCHMARK_ROWS = """
3176668.649403,2441.826833,31850145.137616,52583.267747,274176.269403,3955.733305,393433.320932,2905.524504,5155.99935,5550.583033,5305.206903,1496.564108,4514.658136,1526.035773,10586.405766,298447.135224,2660.771184,8987.957173,232738.797373,71925.557226,10314.402687,8833560.52784,8559.491698,8646.842387,4691.290587,54204.521315,10756.356117,300435.281415,496886.228633,788657.099499,41707.170325,47769.59461,2831.223698,0,0,0,1803152.56951,2214636.533543,2796375.384995,3579055.902268,4394587.942033,0,0,660343.235849,817931,1066790
1729.658242,1092.84017,21088.116175,2181.561212,8341.510344,128243.276818,199655.738311,2877016.416982,240533.431987,21915.745537,17879.480662,3581.593308,8897.2032,791.089495,1624.127997,6885.496848,200188.321352,45966.158284,202020.965804,0,0,8394.867957,0,0,56.725923,4588.997403,8468.790232,14293.064255,702.720207,7287.021889,1604.229107,1581.224657,16.961708,0,0,0,653.824263,849.782387,896.669502,938.983008,1090.404772,0,0,0,-169205,121739
9282294.285122,11033.052208,17156498.36,61001.922682,58675.36145,10221.632371,1035933.543074,27205.520608,66166.089673,84512.766435,24694.23182,18106.763155,57932.119798,0,8738.148693,382788.801916,235481.629905,67913.50648,25030.308157,1877807.771672,216232.96844,38944306.580116,193058.456728,143943.883735,20952.521913,1082270.246825,453996.580314,1138359.637431,2414664.775957,2297035.982829,1757680.604594,909942.348121,43341.039592,0,0,0,6893635.015176,8688106.873882,10865033.876154,13417768.699652,16284338.093319,0,0,0,299871,9380744
670135.519621,15935.950392,136758.167486,10436555.122672,642974.224562,124841.8543,1273212.83191,118698.337471,210401.472189,365949.426649,142526.038295,115596.206229,113873.805598,952869.469934,1392312.690547,2342120.98195,55715.559301,274182.29241,87315.234279,1944976.930696,2063690.905008,1431601.211401,218379.066805,154278.62031,216466.742041,504867.81783,1118313.894525,1059728.343219,234644.772853,1074049.266016,541475.091331,955609.218942,16250.602252,0,0,0,1012419.320938,1941169.299956,2972602.458188,4360590.82753,6561957.285662,0,0,140873.138703,-335531,14379305
898203.891826,8762.997979,2848960.182,199600.978945,10614381.354849,132492.412106,1617939.454585,358843.069015,212023.682695,822873.688836,128358.661555,407633.084091,257400.06227,65515.218207,1287532.859856,263135.025908,187461.703882,8394.048723,4159060.373503,4102094.838276,960230.114463,1398539.875697,1766123.460509,1593578.413059,210672.294352,3523567.545366,459141.006846,938385.291683,798971.68398,1331642.175256,198967.501601,724388.544231,8889.602603,0,0,0,171128.883841,201504.456683,240565.052782,288176.185602,385236.322337,0,0,0,-28415,3840427
1113733.003072,62817.826302,174255.85607,60625.046481,135381.31274,2491570.843382,11959438.90016,1122850.822931,391261.593806,271045.601611,50911.287275,159900.503765,160880.245012,253311.974873,26789.689761,335963.131218,1884462.419914,369384.382898,2638816.777124,5671454.279877,12726441.877578,1116581.691643,194297.043715,89024.701103,519450.601664,1888792.92748,440830.796758,1854341.538752,1082874.771452,882878.17343,161023.931968,506885.673611,14523.843816,0,0,0,745414.166925,1468780.559485,2308242.957631,3083541.280513,5830671.964202,0,0,0,-49497,32744700
3937092.448881,154088.637292,3476672.311124,4905326.02191,2897372.14765,1990057.165336,53691615.695807,1506768.608275,1471180.44942,5431266.008148,8288512.674164,7006697.576732,3903852.247888,13756814.637915,2150494.15009,1278513.284921,1895784.424716,1425448.837053,10749708.301552,5457506.550648,1343843.625121,3911015.555703,655078.862684,125346.51031,316930.786289,5964716.620547,2734012.618118,1379488.44933,964337.198417,16754093.95885,548446.51203,2855982.215968,21959.315541,0,0,0,597782.956802,809676.41356,1012427.073019,1298901.384562,1990152.763628,0,0,0,830078,97676120
34625.514073,8296.747645,806565.89389,28336.449633,63950.4484,117773.475085,1079196.79515,4788501.33293,2126926.607578,477465.609552,1702922.205593,668551.604918,276425.457289,1147638.747449,202046.406988,93272.231896,0,139333.697027,20979917.359032,143891.28215,80907.853744,388617.674954,10313.297443,3078.440701,33627.796841,161545.215613,157951.719274,303839.920102,129537.849627,65922.289993,105346.177162,38286.468329,3317.429939,0,0,0,0,0,0,0,0,0,0,0,35349,5090499
75729.569614,8382.903014,18351.947437,0,32804.327472,487893.563009,1220253.034996,589219.973933,25675176.833481,15812696.333808,3455782.566017,9063752.977492,8152087.701258,12574613.688965,1275805.955991,638268.915013,321268.184987,112297.653819,15682289.060615,0,23990.430165,17603.883684,0,0,0,303028.738766,519.451231,2512.833884,0,235533.502115,0,0,6323.969232,0,0,0,0,0,0,0,0,0,0,0,-823866,41689757
91395.147225,81080.516027,1725499.545849,106818.834728,474304.804422,2628580.581974,2108703.586661,515280.558888,1231365.320863,14997256.285316,1807143.150773,3862186.116552,14269233.800525,14490289.919946,1243969.088839,836543.730609,669633.669676,408974.537342,17961111.49645,1071212.253315,640269.63111,1127192.080525,159658.443554,117107.864081,105159.331322,888437.524384,741348.759014,1492812.266678,413370.193203,395325.11008,195723.402535,906764.058284,16634.612911,0,0,0,65262.497622,110827.924675,158672.533635,219781.167267,360485.662547,0,0,5876919.990592,-170398,11234080
181584.795358,8795.266538,121275.182767,31529.41658,197033.985324,762787.55401,582417.529558,76838.587709,333800.966422,959220.101657,52786712.320799,7621241.076727,5988039.193176,5128154.799277,199644.679026,1907720.485481,937051.627178,319464.89386,725304.569023,2635813.07926,642490.172081,1019361.251141,4217178.432416,397508.630693,539187.5211,8994542.331553,1110410.742803,721870.998481,1186916.842688,1800734.021294,341603.268437,2121995.76969,51306.47006,0,0,0,1029682.445948,1597061.482377,2114840.313987,2725667.986458,3654019.478894,0,0,11803276.73017,4533250,182561366
123336.121725,55548.679731,77898.998085,47106.831178,146023.508313,421251.731134,399179.328987,232742.744763,320846.766084,953340.479053,2983920.232679,17351162.909988,4433530.077519,10421960.989426,219809.662716,972816.912437,1431406.583655,609580.730413,11982236.759341,1528397.134272,1653231.502529,1783158.693278,1956023.34583,246336.963134,617993.567506,4252552.729366,1571970.008723,651291.028771,579198.994931,504447.42023,296325.23468,1836366.073756,8578.816357,0,0,0,419546.608568,712468.594157,1020042.532616,1412885.603733,2317418.772941,0,0,9129903.327394,319409,33530111
130845.495923,110933.030149,265869.103734,15482.405161,76495.035406,1348233.08769,566510.308695,161840.386782,476240.348089,1807234.562825,1531897.27731,782085.715429,18251032.979187,4448300.235956,46874.112624,889902.346618,668590.837072,817501.297081,6624737.993483,444693.968881,435433.912524,231123.974082,62788.007703,26697.182382,181964.646369,1080489.28642,274220.706701,381562.048782,245241.052986,202945.662159,78739.671596,92721.356421,5249.357423,0,0,0,129559.277057,220015.879283,314997.119256,436310.134904,715637.0585,0,0,48069840.137358,71217,55425369
162807.82042,104706.545583,28309.001406,11388.801479,77919.810961,235609.243844,276474.855299,186074.340845,129990.248145,227891.448858,7761.744362,46450.126456,504034.624445,63368423.971679,16154.946882,2506352.148473,86976.919266,512195.815353,33748.098646,689723.493997,5999229.752925,127692.640642,109511.872282,22521.650779,42908.728248,950041.008947,604175.401715,1433656.03474,142061.367544,202754.589225,79044.102855,6901987.438701,3423.47494,0,0,0,1415038.866106,2920511.34203,4722059.733759,6386205.862204,12282359.563424,0,0,30421244.562536,594625,93628059
11993.020881,1975.013451,177665.738275,73212.004395,30806.914484,14119.2997,27510.967401,5440.976406,12584.309763,32898.991444,17802.232066,11367.312409,22245.250479,10425.240715,625846.102625,123428.080287,11281.52141,131716.480836,2277359.796973,845345.874319,181221.387076,2034054.0862,320422.182823,199006.035698,718525.881343,1267699.880912,716829.398451,567676.167313,1979213.377935,705965.020555,731866.170855,711654.356162,9905.37658,0,0,0,308569.811607,519957.450359,761361.209228,1090444.259463,1766577.509623,0,0,3804563.309503,342525,3255487
308647.156149,99055.081846,3963196.352758,3352992.029228,1399632.525948,524571.631137,6938403.575103,1134364.679577,3183818.593231,4558012.277647,11965846.085985,3355443.991014,7406409.090633,6093720.74699,1379747.365387,6646796.443925,528973.707377,354776.719138,212510.215495,599134.069005,106474.862727,104337.537939,209925.488572,55417.468512,65738.542306,290128.771681,877307.551125,278815.298416,276008.749972,1286063.101156,110596.730105,57849.796085,1465.074412,0,0,0,1342.644721,2771.096421,4480.476634,6059.484157,11653.987485,0,0,0,0,3546024
1023197.226664,193195.848723,1858543.742257,875951.674615,1776941.278281,2730467.004629,9247108.423427,1588275.784927,7633747.180866,2987127.25256,6622461.480996,1280890.03451,1523300.440447,2103407.622014,95550.347907,430395.363557,9773501.954391,652230.479149,538832.920042,2679539.560867,2576924.627449,1139925.719737,865126.750287,725878.228151,1462198.999733,4291155.489302,298402.887811,730100.185981,2562565.110284,1622052.970156,694463.45183,552706.902038,1794.288013,0,0,0,2714651.936069,3528262.155408,3722935.564475,3898619.532269,4527316.580177,0,0,0,0,121725
108612.76832,14673.830113,811319.628757,379948.492618,476928.340686,125063.241191,3160791.410422,531733.97735,4168403.959501,846712.785885,255803.147965,239025.930047,644687.652766,380332.404592,52543.736767,199641.583042,311352.620032,1920211.786107,295367.702291,171125.302668,567177.263714,2302660.764054,343853.230207,337761.821243,1352240.611044,850071.987101,350684.493538,1072502.449818,1215202.609911,2125070.487666,340789.785719,533095.781602,6796.736545,0,0,0,755200.209361,981541.789222,1035698.787153,1084573.03416,1259472.85682,835977.921655,744306.078345,0,0,394992
191016.586381,45182.283617,178049.407053,29626.147874,88725.608643,201821.490305,468557.109502,65301.618781,264302.321638,229663.403821,150272.562962,162273.297328,130469.862408,35857.174773,26364.767528,28531.902035,614690.893827,182170.410696,37195.356443,706309.87966,276659.304707,1146238.792795,505328.504954,104214.136228,9340490.660827,1268198.917576,523444.53158,1660354.792679,269644.356054,188382.968356,216776.574923,270249.890873,12868.008079,0,0,0,0,0,0,0,0,0,0,261037601.475094,370730,169311
3426182.705208,72691.605781,11192530.599847,5611180.342108,3181769.305497,1392268.610298,12171474.977191,1853696.013645,3438350.582368,3895284.844318,11796408.074009,5348482.395482,6140644.25768,10409453.338402,2553320.161471,1926527.313038,1802320.91045,850335.939647,10584114.988069,15324872.581081,2676809.645732,13425021.778747,9093261.956333,569318.535341,649831.72392,4757135.782062,2041076.916543,2172863.736035,2179964.429351,11503317.024413,1410928.419453,3470931.826348,39034.343656,0,0,0,10439628.926171,15969606.361904,22079341.667816,28882279.811955,43420729.292757,0,0,20560907.275874,367167,36069987
1164410.453605,621978.600254,4624175.918875,1962097.163881,1944352.973266,1410751.27878,8134226.21295,4496422.609412,4025564.046623,2878159.743233,2918136.147056,2077733.143546,2999978.281252,2761595.976951,802741.185263,1178115.048234,526074.043481,2155595.394775,2746111.288104,20605885.705732,12695384.221649,2092242.166306,1026250.983616,505934.319309,586439.990447,3018385.524329,1580340.404855,1824144.66502,575050.215106,1318693.96896,316883.358743,822583.687654,1726176.197837,0,0,0,1898119.964522,2918887.317706,4059653.730393,5330607.43237,8042072.700474,0,0,452756.935431,91307,32710668
381925.897271,68515.099453,363703.177658,424774.885995,386985.352081,212200.992494,1337518.326114,284230.905119,669299.335819,771341.862511,889929.024873,405771.280948,827454.651137,723852.042525,158346.975146,1389485.921833,205467.853946,426017.996778,746994.337441,11856658.123794,1422055.502041,808946.98017,1940733.467121,3251101.149932,1215039.743895,7022014.168564,2643463.508542,2901703.947408,2622576.021589,4181819.916106,1368901.558897,3339690.906968,3406.960228,0,0,0,6799852.685192,13875152.716174,18956603.103062,24644932.62883,33965923.992347,0,0,0,0,7089182
231965.369702,21133.022591,304173.859792,182474.483203,301420.22212,491653.557197,797947.255695,162259.741297,478432.815887,473234.974415,1482309.502045,360185.73102,533601.174381,529040.075948,182032.343453,391354.532052,132584.991648,390026.425731,752909.336906,10221319.581778,1916287.396682,1650300.623632,20039223.579063,8689180.857025,923446.92392,17443923.827016,1916338.69977,3932770.729988,3361628.732192,1550256.648479,2168312.200586,1306401.247359,24936.900976,0,0,0,3424879.331599,6018745.620495,8336778.454266,11093711.346977,14619050.93192,0,0,31142015.951196,27934,13281358
978563.864928,73503.179481,1399333.478995,979298.426942,775504.976906,361333.921531,3324753.84395,597628.11407,1539139.660315,1690988.648112,2955885.874698,1168339.433394,2499857.810711,2842334.465756,417284.672509,878587.397706,1206009.729904,559137.347635,4479835.64171,8614607.551681,2551400.378372,3065333.083173,1702681.746977,32304594.909524,25802029.773576,4864463.69632,1232116.703099,2406114.620682,1467995.94844,2996167.89191,778213.212963,2446299.96941,0,0,0,0,3492739.755337,7620431.395168,11989338.1975,17048099.375651,27492158.300966,125176.833827,111450.166173,0,0,5566747
49899.632594,6053.520679,267477.389443,275313.939826,168928.206108,107634.612947,427637.131353,72903.782644,329657.531965,235550.297988,311644.122895,293193.205654,156563.471726,278012.105615,134787.494236,475072.028366,101277.938582,507450.071513,620295.276148,18692554.948706,1445146.391043,7903990.260989,1874705.408582,5036820.275919,7267540.709506,7137157.447318,1854399.816858,537604.526922,2987059.612238,3737550.282489,605351.569137,1529222.249673,2547.661575,0,0,0,14399068.276923,21177672.514328,25880462.935869,33547306.292499,51119819.428116,0,0,50981735.631028,0,246837
1163505.124591,181329.255074,5288757.437848,1368264.142315,1101570.21453,2406720.777987,11956277.92783,1585644.380806,4718311.764569,2786837.755469,6934264.857963,3869895.024513,4048225.984425,6099786.776464,921491.632875,2068299.317407,1887983.272589,1686308.341334,21623650.963515,16632873.799812,4731143.312267,2639419.488768,8515671.931194,4490763.707866,2303622.295794,14273413.529389,3751364.416637,2691888.84876,2927634.995629,1316912.215265,967941.301917,1626007.578002,4800.995518,0,0,0,467889.799425,672430.526332,836806.556354,1150244.961714,1806496.293327,0,0,88450450.493923,0,18939477
199782.349788,198662.160113,534797.699929,441253.249589,509773.475805,606940.32655,1435656.885985,312715.520375,1761521.446958,1042420.123936,2198285.372407,667562.755945,563284.501571,3238634.732363,163973.380404,2544631.85575,1214490.92001,837083.555296,7940811.703119,8825604.916663,6213443.245643,1223427.694219,6121910.845157,7786413.993963,9904291.528859,10400166.703124,6986185.426136,4946231.633188,2818803.238201,2975045.932558,2395351.35359,708241.538726,4094.073712,0,0,0,668491.242364,868039.791512,1028408.826737,1334210.307221,1974490.69253,0,0,0,0,10376791
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,128011.282378,0,0,0,0,0,0,0,0,0,0,0,2658653.073962,0,0,0,326069.171126,468612.191655,583164.712201,801597.773064,1258934.795613,85704140.352424,76305977.647576,0,0,20823
2639.831717,670.119251,24153.580887,7022.590022,15077.813523,21676.887356,92014.679886,16063.800474,62290.66749,67885.122606,49944.536682,48565.067557,60841.254674,39225.91018,2814.487486,127009.10845,15881.972041,14068.163887,46542.058047,609920.042035,47775.569826,47166.936235,85919.18772,250436.67407,79541.154101,253040.972785,43888.164809,3360.746662,49458.109281,17222.331459,12872.702031,58138.336969,410.557048,0,0,0,2040306.778955,3822750.137101,7472289.791589,13878128.72657,24525588.428535,38140478.83768,33958062.16232,0,0,192290
94362.60456,9274.527922,82259.067904,48672.378577,56443.762749,29433.620349,193537.416338,39550.741943,106898.123567,144880.745538,136146.854956,94378.750513,165535.4293,203925.120549,26486.613507,133994.638151,41187.712164,95935.056935,318404.995188,1218620.597537,159898.956408,332653.171118,217333.056086,414672.397669,128622.671168,524214.747661,181581.645196,74604.24902,248648.026087,538602.883491,165532.570562,131572.250574,686.470106,0,0,0,8149942.056971,9840182.552285,11389612.405083,13682804.029484,19324471.102782,58645144.303573,52214222.696427,0,0,193345
68877.721488,22581.064438,73971.820785,74994.816131,68772.08662,55208.117181,246990.008945,49809.990215,203890.697283,170569.396848,94123.348487,85636.243789,144681.632948,76490.852575,23705.561025,147759.73189,30787.609416,77978.971163,181929.769523,311456.12294,482895.707662,78325.305778,1492105.541145,511180.106666,155026.243611,1350577.243917,312249.051006,166763.872102,889399.023327,285598.267954,1328058.002081,284731.800346,1124.700593,0,0,0,2305172.944245,3452697.30175,5075960.395522,7016189.21246,10748828.910793,1481873.286765,1319373.713235,575386.805351,0,1009758
102344.633013,21493.114653,190928.420332,88176.539092,86601.53676,145013.535615,307023.643231,122469.007813,311819.940138,281171.59789,374220.514701,216841.140337,288312.893026,234145.843844,29831.970097,370240.754223,58930.168714,263166.320959,478949.404899,2903454.640709,3142806.592097,374468.6771,505389.176163,902924.87129,243207.011797,1738266.280897,969476.422492,318990.468291,1041081.327066,393420.758692,397262.998175,481385.834877,587.850672,0,0,0,5393362.300684,7236366.202695,8923847.083408,11587995.472068,17400657.051486,0,0,0,0,781297
326563.132635,13747.852695,70910.874967,17523.033183,74897.304697,160078.940388,694677.280549,24916.129508,45136.212237,119677.53446,62535.181044,51051.443044,73647.185134,19677.79085,18218.276539,306051.351542,163045.527927,38858.730504,31763.151703,516897.560745,70900.204152,202387.424378,274104.182632,58350.808917,308966.979997,205644.518233,139408.12918,50126.324192,31198.664858,413009.057471,72965.14021,48254.06101,99113.010417,0,0,0,0,0,0,0,0,0,0,0,0,0
6027450,665949,12718635,6658514,6765399,1386293,27706692,5319045,9931088,18216751,34881414,14834875,23211838,21970308,4079120,22337715,6517436,8021060,88059844,97459030,35026423,29557456,36152166,44752740,20776346,94102706,46070383,79178454,76439854,76533125,11714058,18525618,0,0,0,0,0,0,0,0,0,0,0,0,0,915000
21366389.239344,634198.263287,5942474.328427,2901143.747351,5025274.900184,119959.415,29001971.97161,2580103.218342,6348096.661305,10425940.297695,20533975.608585,3338868.954422,10669203.607978,513256,2002519.334392,7642362.618376,7661389.414118,4604896.972569,14196850.971279,61668594.485245,4769637.072186,7932170.863481,24071476.47608,51326299.875122,81406534.982655,23291498.960587,20131980.967286,168573.236,2722024.605668,17786767.111726,2439403.149342,5184602.384356,4804.306,0,0,0,0,0,0,0,0,0,0,0,0,0
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,352707156.91311,0,4573798.056749,13345262.328067,22532654.024549,34999474.066248,65877586.730902,27322834.623569,328807.591496,0,0,20976017.701017
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,10929551.445377,2411234.856781,21195345.416516,0,0,0,0,0,26871826.231317,5568177.347597,0,0,2182286.30953
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,66449666.379666,8535053.336909,34527135.640831,0,0,0,0,0,37105077.818267,7688634.632048,0,0,3704223.104547
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,146713084.012517,15921394.743501,42973607.835967,0,0,0,0,0,40084222.542909,8305950.553496,0,0,4587365.491227
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,260565664.889051,22759373.458262,51451513.159141,0,0,0,0,0,40363416.533871,8363803.028526,0,0,5741953.444984
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,500159218.273389,55019930.820816,119824944.203957,0,0,0,0,0,49419646.21493,10240366.702712,0,0,16299803.787626
-7780.953806,-13187.383634,8103559.993292,1696525.263304,815290.064042,10863790.08733,4552836.406099,531633.640347,2441199.20354,915395.116871,5027744.107372,1715010.015765,1678430.739935,5324069.107411,666060.11176,373302.608995,2751429.609362,101172.833513,10078830.690841,9259077.657866,-1093603.200099,5504641.873434,3618466.708529,6798588.953219,22235030.305495,1962582.567052,1797176.655414,29680.704462,177058.759416,661664.485698,2214136.505461,1639843.361772,-4656.600059,0,974091.854565,90704568.055107,6293628.810474,20857383.160932,39340204.955991,68512156.88334,175694020.353566,0,0,0,0,4591073.685024
-241541.282832,-15564.954079,6310147.765809,813615.906083,467536.717693,10485707.076428,1495018.942,303791.313092,336205.99052,479499.93739,1110316.989052,642550.066057,636639.288609,3618269.08703,449805.783357,196219.264364,1108580.663227,35770.82842,8314086.789682,7281659.345391,-1886143.809294,4403798.548177,2478590.203825,5373867.383594,18781356.471777,1182950.956073,1294133.127229,1528.022647,63511.033396,15477.811586,1869218.593518,1298896.140182,0,0,85008.016055,10627589.587011,335789.371392,1112821.837989,2098951.668491,3655387.819232,9373953.632869,110330998.822376,0,0,0,306165.196847
5473063,395710,5353878,2214616,1339137,3106579,22183307,3818092,9545523,4203039,55369103,12096313,9148860,19315455,727198,6792479,16546204,4071808,5289743,13334189,26926605,3941265,27985861,10304822,53154142,20879999,5377488,46736046,8938740,10552946,4751417,3461403,0,0,0,147304037.307651,-28405490.402609,-11082714.736553,14373005.671746,42268228.502115,141425199.841515,-2060783.463065,11422900,0,0,-89650619.720802
0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6843082,0,0
2014845.997293,26854.074426,17394527.912472,15603966.083262,5034784.318081,49101858.421242,54859264.68029,3432898.828219,42205727.144635,5944756.648043,75595801.29499,20058660.963756,18190976.363478,24770619.80556,2836376.77049,1837781.508265,29863906.313294,486548.365498,9259905.548197,8772824.511499,21695046.937207,8334591.714908,12296063.611567,4727122.788065,1113631.240072,8865336.516288,3196089.25007,4132508.036891,1769704.60152,10549837.59099,1114503.75168,2318268.11369,3106.294059,1695600,0,24054850.829527,8492131.503082,13917322.059299,19577309.256027,26522849.544283,40550951.276569,5012096.898904,60133.632309,78977892,-281399,1238870
"""

# endregion

# region 11. Published table entries for the final comparison only
# ----------------------------------------------------------------------------------------

# Changing a reference value here cannot change the model solution.
PAPER_ROWS = """
id,item,paper_value,unit,table
saving_share_q1,Q1 net savings / total receipts (benchmark SAM),-0.411,share,Table 3
q1_saving_change,Change in Q1 net savings (base case),-4.189,trillion won,Table SI6(a)
inv_benchmark,Domestic real investment: benchmark equilibrium,563.107819,trillion won,Table SI6(b)
inv_state_a,Domestic real investment: State A,553.671748,trillion won,Table SI6(b)
inv_policy,Domestic real investment: policy equilibrium,554.352464,trillion won,Table SI6(b)
fixed_price_effect,Fixed-price effect (State A minus benchmark),-9.436071,trillion won,Table SI6(b)
price_adjustment_effect,Price-adjustment effect (policy equilibrium minus State A),+0.680716,trillion won,Table SI6(b)
total_change,Total change in domestic real investment (base case),-8.755355,trillion won,Table SI6(b)
base_maintained,Baseline closure / saving response maintained,-8.755,trillion won,Table 5
base_blocked,Baseline closure / saving response blocked,-5.796,trillion won,Table 5
fs_maintained,Fixed foreign savings / saving response maintained,-12.237,trillion won,Table 5
fs_blocked,Fixed foreign savings / saving response blocked,-8.467,trillion won,Table 5
p1_other,P1 contribution / omitted goods-market equation: Other,+0.4089,trillion won,Table SI16(b)
p1_real_estate,P1 contribution / omitted goods-market equation: Real estate,-0.7261,trillion won,Table SI16(b)
"""

# endregion

# region 12. Data provenance, scope and code license
# ----------------------------------------------------------------------------------------

# # Data sources
#
# ## The benchmark SAM
#
# The input matrix was copied from Benchmark_SAM_2020.xlsx in the core replication package.
#
# - 46 accounts: 33 industries, 2 factors of production (labor, capital), enterprises, households in 5 income quintiles, central government (with social security funds), local governments, the capital account, inventories and the rest of the world. ACCOUNT_LABELS lists the codes and English names.
# - Each entry is the amount paid by the column account to the row account.
# - Unit: million won, rounded to six decimal places. After rounding, the row and column totals of an account differ by at most 5 won. The tables of the paper are in trillion won.
# - One national region, year 2020.
# - The SAM was built by the authors. Sections 3.1 and SI1 of the paper describe the method.
#
# ## Statistics from which the SAM was built
#
# The source files are not part of this edition. They can be obtained from their publishers.
#
# | Statistic | Publisher | Where to find it |
# |---|---|---|
# | 2020 regional input-output tables (producer prices, 33 sectors) | Bank of Korea | Press release on the 2020 regional input-output tables (2 July 2025), https://www.bok.or.kr |
# | Income accounts by institutional sector, 2020 (table 2.1.4.2) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
# | Total revenue, total expenditure and net lending of general government by subsector, 2020 (table 2.1.8.3) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
# | Final consumption expenditure of households by purpose, 2020 (table 2.1.7.1.3) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
# | Final consumption expenditure of non-profit institutions serving households by purpose, 2020 (table 2.1.7.3.1) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
# | Household distributional accounts, 2018-2024 (table 2.1.11.1, experimental statistics) | Bank of Korea | ECOS, https://ecos.bok.or.kr |
# | Household income and expenditure by income quintile, 2020 (table DT_1L9U103) | Statistics Korea, now the Ministry of Data and Statistics | KOSIS, https://kosis.kr |
# | Survey of Household Finances and Living Conditions, 2021 survey (income of 2020), household-level data, DOI 10.23333/PN.50150141.V3.1 | Statistics Korea, Financial Supervisory Service and Bank of Korea | MDIS, https://mdis.kostat.go.kr |
#
# The household-level data of the survey must be obtained directly from the Microdata Integrated Service (MDIS). This edition holds no household-level data.
#
# ## Terms of use
#
# - The MIT License below covers the program code only.
# - It does not cover the benchmark SAM or the statistics listed above. The statistics remain subject to the terms of use of their publishers. Give the source when you use them.
# - The benchmark SAM is a compilation made by the authors from those statistics. Cite the paper when you use it.
#
# MIT License
#
# Copyright (c) 2026 Ji-Won Park and Woosung Kim
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# endregion

if __name__ == "__main__":
    main()
