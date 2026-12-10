"""VIFC Green Bond Facility (VGBF): the one calculation engine.

Every figure in the report, Excel model, app, slides and hub is produced here from
assumptions.yaml. Exact arithmetic with fractions, so nothing is rounded silently.
Display rule: a terminating result is shown in full; a repeating one to 4 decimals.
"""
from __future__ import annotations

from fractions import Fraction as Fr
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def load_assumptions(path: str | Path | None = None) -> dict:
    p = Path(path) if path else HERE / "assumptions.yaml"
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def flat_params(a: dict) -> dict:
    """{section.key: value} with numbers as exact fractions."""
    out = {}
    for sec, items in a.items():
        for k, spec in items.items():
            v = spec["value"]
            if isinstance(v, bool):
                out[k] = v
            elif isinstance(v, list):
                out[k] = [Fr(str(x)) for x in v]
            else:
                out[k] = Fr(str(v))
    return out


# ---------- formatting -------------------------------------------------------

def _terminates(q: Fr) -> bool:
    d = q.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return d == 1


def fmt(x, max_dp: int | None = None, sign: bool = False) -> str:
    """1,234.56 style. Terminating -> full digits; repeating -> 4 decimals."""
    if isinstance(x, float):
        x = Fr(str(x))
    if isinstance(x, int):
        x = Fr(x)
    neg = x < 0
    q = -x if neg else x
    if _terminates(q):
        # exact decimal expansion
        ip = q.numerator // q.denominator
        rem = q - ip
        digits = ""
        while rem and len(digits) < 30:
            rem *= 10
            dgt = rem.numerator // rem.denominator
            digits += str(dgt)
            rem -= dgt
        if max_dp is not None and len(digits) > max_dp:
            digits = digits[:max_dp]  # only used for display of rates where caller asks
    else:
        scaled = round(q * 10000)
        ip, frac = divmod(scaled, 10000)
        digits = f"{frac:04d}"
    s = f"{ip:,}"
    if digits:
        s += "." + digits
    if neg:
        s = "−" + s
    elif sign and x > 0:
        s = "+" + s
    return s


def pct(x, sign: bool = False) -> str:
    return fmt(x * 100, sign=sign) + "%"


# ---------- the model --------------------------------------------------------

def stack(p: dict, enhanced: bool = True, grossup: bool = True, hedge_margin=None,
          spread_add=Fr(0), grant=Fr(0)) -> dict:
    """All-in yearly cost of the Facility, as a share of the bond, in USD and in VND terms."""
    hm = p["hedge_margin"] if hedge_margin is None else hedge_margin
    s = {}
    s["spread"] = (p["spread_enhanced"] if enhanced else p["spread_plain"]) + spread_add
    s["coupon"] = p["ust7"] + s["spread"] - p["greenium"]
    s["pcg"] = p["pcg_fee"] * p["pcg_coverage"] if enhanced else Fr(0)
    s["issue"] = (p["underwriting_fee"] + (p["fixed_issue_usd"] - grant) / p["bond_usd"]) / p["tenor_years"]
    s["running"] = p["running_usd"] / p["bond_usd"]
    s["wht"] = s["coupon"] * p["wht_rate"] / (1 - p["wht_rate"]) if grossup else Fr(0)
    s["margin"] = p["facility_margin"]
    s["usd_allin"] = s["coupon"] + s["pcg"] + s["issue"] + s["running"] + s["wht"] + s["margin"]
    s["hedge_margin"] = hm
    s["hedge"] = p["vnd_funding_cost"] - p["ust7"] + hm
    s["vnd_allin"] = s["usd_allin"] + s["hedge"]
    s["bank_allin"] = p["bank_rate"] + p["bank_fee"] / p["tenor_years"]
    s["gap"] = s["vnd_allin"] - s["bank_allin"]
    s["breakeven_hedge"] = s["bank_allin"] - s["usd_allin"]
    # spread at which the Facility costs the same as the bank loan
    other = s["pcg"] + s["issue"] + s["running"] + s["margin"] + s["hedge"]
    w = p["wht_rate"] if grossup else Fr(0)
    s["breakeven_spread"] = (s["bank_allin"] - other) * (1 - w) - p["ust7"] + p["greenium"]
    # VND-terms decomposition: both routes start from the same VND funding cost
    s["stack_over_funding"] = s["vnd_allin"] - p["vnd_funding_cost"]
    return s


def compute(p: dict) -> dict:
    r = {}
    n, B, T = p["n_projects"], p["bond_usd"], p["tenor_years"]
    r["loan_usd"] = B / n
    r["loan_vnd"] = r["loan_usd"] * p["spot_sell"]
    r["bond_vnd"] = B * p["spot_sell"]
    r["bond_vnd_bn"] = r["bond_vnd"] / 10**9
    r["bond_vs_green2025"] = r["bond_vnd_bn"] / p["green_vnd_2025_bn"]
    r["green_change_2025"] = (p["green_vnd_2025_bn"] - p["green_vnd_2024_bn"]) / p["green_vnd_2024_bn"]
    r["bond_share_private_need"] = B / (p["ccdr_private_bn"] * 10**9)

    base = stack(p)
    for k, v in base.items():
        r[k] = v
    r["coupon_usd_year"] = base["coupon"] * B
    r["wht_usd_year"] = base["wht"] * B
    r["pcg_usd_year"] = base["pcg"] * B
    r["guaranteed_usd"] = B * p["pcg_coverage"]
    r["arranger_fee_usd"] = p["underwriting_fee"] * B
    r["issue_upfront_usd"] = p["underwriting_fee"] * B + p["fixed_issue_usd"]
    r["funding_diff"] = p["vnd_funding_cost"] - p["ust7"]
    r["gbond_diff5"] = p["vgb5"] - p["ust5"]
    r["bank_margin"] = r["bank_allin"] - p["vnd_funding_cost"]
    r["coupon_over_ust"] = base["coupon"] - p["ust7"]

    # scenarios
    plain = stack(p, enhanced=False)
    pkg = stack(p, grossup=False, hedge_margin=Fr(0), grant=p["review_usd"])
    stress = stack(p, hedge_margin=p["hedge_margin"] + p["stress_hedge_add"], spread_add=p["stress_spread_add"])
    sc = {"base": base, "plain": plain, "package": pkg, "stress": stress}
    r["sc"] = sc
    for name, s in sc.items():
        r[f"{name}_vnd_allin"] = s["vnd_allin"]
        r[f"{name}_usd_allin"] = s["usd_allin"]
        r[f"{name}_gap"] = s["gap"]
        r[f"{name}_gap_vnd_year"] = s["gap"] * r["loan_vnd"]
    r["pcg_value"] = plain["vnd_allin"] - base["vnd_allin"]          # what the guarantee saves
    r["pcg_spread_saving"] = plain["spread"] - base["spread"]
    r["pcg_saving_ratio"] = r["pcg_value"] / base["pcg"]              # saving per unit of fee
    r["package_saving"] = base["vnd_allin"] - pkg["vnd_allin"]
    r["wht_free_breakeven_hedge"] = stack(p, grossup=False)["breakeven_hedge"]

    # hedge-cost sensitivity
    r["hedge_rows"] = [{"h": h, "vnd": base["usd_allin"] + h, "gap": base["usd_allin"] + h - base["bank_allin"]}
                       for h in p["hedge_grid"]]
    # unhedged USD loan: expected VND cost = USD cost + yearly depreciation (approximation)
    r["dep_rows"] = [{"d": d, "vnd": base["usd_allin"] + d, "gap": base["usd_allin"] + d - base["bank_allin"]}
                     for d in p["dep_grid"]]
    r["unhedged_2025"] = base["usd_allin"] + p["vnd_dep_2025"]
    r["unhedged_2024"] = base["usd_allin"] + p["vnd_dep_2024"]
    r["unhedged_saving_headline"] = base["bank_allin"] - base["usd_allin"]

    # floating-rate risk on the bank loan: +2.50% from year 3 (SNI: coupons +250 bp in 18 months)
    r["rate_shock"] = Fr(25, 1000)
    r["shock_years"] = Fr(5)
    r["bank_avg_shocked"] = base["bank_allin"] + r["rate_shock"] * r["shock_years"] / T
    r["gap_vs_shocked"] = base["vnd_allin"] - r["bank_avg_shocked"]
    r["shock_saving"] = -r["gap_vs_shocked"]
    r["breakeven_rise_avg"] = base["gap"]
    r["package_breakeven_rise_avg"] = pkg["gap"]

    # credit: losses by number of defaulted projects
    loss1 = r["loan_usd"] * (1 - p["recovery_rate"])
    cap = r["guaranteed_usd"]
    r["loss_per_default"] = loss1
    rows = []
    for k in range(int(n) + 1):
        L = loss1 * k
        g = min(L, cap)
        inv = L - g
        rows.append({"k": k, "loss": L, "guarantor": g, "investors": inv, "inv_pct": inv / B})
    r["credit_rows"] = rows
    r["defaults_absorbed"] = int(cap // loss1)
    r["first_investor_loss_k"] = r["defaults_absorbed"] + 1

    # Facility (VIFC member) economics, USD a year
    inc = base["margin"] * B
    pre = inc - p["opex_usd"]
    r["fac_income"] = inc
    r["fac_pretax"] = pre
    r["fac_tax_vifc"] = pre * p["cit_vifc"]
    r["fac_tax_std"] = pre * p["cit_standard"]
    r["fac_after_vifc"] = pre - r["fac_tax_vifc"]
    r["fac_after_std"] = pre - r["fac_tax_std"]
    r["fac_tax_saving"] = r["fac_tax_std"] - r["fac_tax_vifc"]
    r["fac_tax_saving_exempt"] = r["fac_tax_std"]                    # years 1-4: no tax at all
    r["fac_tax_saving_7y"] = r["fac_tax_std"] * 4 + r["fac_tax_saving"] * 3 + r["fac_tax_vifc"] * 3 / 2
    r["fac_breakeven_margin"] = p["opex_usd"] / B
    r["fac_tax_saving_pct"] = r["fac_tax_saving_exempt"] / B

    # ---- FX design options (decision 06/12/2026: option 3 is the main design) ----
    w = p["wht_rate"]
    nw = stack(p, grossup=False)                                      # with contractor-tax exemption
    r["opt0_vnd"], r["opt0_gap"] = base["vnd_allin"], base["gap"]     # each project hedges at market
    r["opt1_rows"] = []                                               # VND-denominated, USD-settled bond
    for prem in p["vnd_note_premium_grid"]:
        c = p["vnd_funding_cost"] + p["spread_enhanced"] + prem
        tot = c / (1 - w) + base["pcg"] + base["issue"] + base["running"] + base["margin"]
        r["opt1_rows"].append({"prem": prem, "coupon": c, "vnd": tot, "gap": tot - base["bank_allin"]})
    r["opt1_min_gap"] = r["opt1_rows"][0]["gap"]
    r["opt1_min_vnd"] = r["opt1_rows"][0]["vnd"]
    r["opt2_vnd"] = base["usd_allin"]                                 # USD-linked revenue: natural hedge
    r["opt2_gap"] = base["usd_allin"] - base["bank_allin"]
    h3 = p["pooled_hedge_target"]                                     # pooled hedging channel
    r["opt3_hedge"] = h3
    r["opt3_vnd"] = nw["usd_allin"] + h3
    r["opt3_gap"] = r["opt3_vnd"] - base["bank_allin"]
    r["opt3_vnd_no_exempt"] = base["usd_allin"] + h3
    r["opt3_gap_no_exempt"] = r["opt3_vnd_no_exempt"] - base["bank_allin"]
    r["usd_allin_wht_free"] = nw["usd_allin"]
    r["hedge_cut_needed"] = base["hedge"] - base["breakeven_hedge"]
    r["hedge_cut_needed_wht_free"] = base["hedge"] - nw["breakeven_hedge"]
    r["opt3_hedge_rows"] = [{"h": h, "gap": base["usd_allin"] + h - base["bank_allin"],
                             "gap_free": nw["usd_allin"] + h - base["bank_allin"]}
                            for h in [Fr(15, 1000), Fr(2, 100), p["vnd_funding_cost"] - p["ust7"]]]
    r["opt3_15_gap"] = r["opt3_hedge_rows"][0]["gap"]
    r["opt3_15_gap_free"] = r["opt3_hedge_rows"][0]["gap_free"]
    r["opt3_fd_gap"] = r["opt3_hedge_rows"][2]["gap"]
    r["opt3_fd_gap_free"] = r["opt3_hedge_rows"][2]["gap_free"]

    # ---- tenor sensitivity: 7 years (base) vs 10 years ----
    def tenor_case(T2, ust, sp_add, vnd_add):
        q = dict(p); q["tenor_years"] = T2; q["ust7"] = ust
        q["vnd_funding_cost"] = p["vnd_funding_cost"] + vnd_add       # VND term premium for longer money
        b = stack(q, spread_add=sp_add)
        f = stack(q, grossup=False, spread_add=sp_add)
        shocked = b["bank_allin"] + r["rate_shock"] * (T2 - 2) / T2
        return {"T": T2, "ust": ust, "coupon": b["coupon"], "vnd": b["vnd_allin"], "bank": b["bank_allin"],
                "gap": b["gap"], "hedge": b["hedge"], "be_free": f["breakeven_hedge"],
                "cut_free": b["hedge"] - f["breakeven_hedge"], "shock_gap": b["vnd_allin"] - shocked}
    r["tenor_rows"] = [tenor_case(T, p["ust7"], Fr(0), Fr(0)),
                       tenor_case(Fr(10), p["ust10"], Fr(0), Fr(0)),
                       tenor_case(Fr(10), p["ust10"], p["long_spread_add"], p["long_vnd_add"])]
    r["tenor10_real_vnd"] = r["tenor_rows"][2]["vnd"]
    r["tenor10_real_gap"] = r["tenor_rows"][2]["gap"]
    r["tenor10_real_be_free"] = r["tenor_rows"][2]["be_free"]
    r["tenor10_real_cut_free"] = r["tenor_rows"][2]["cut_free"]
    r["tenor10_real_hedge"] = r["tenor_rows"][2]["hedge"]
    r["vnd_funding_10y"] = p["vnd_funding_cost"] + p["long_vnd_add"]
    # ---- answers to the group's review (10/12/2026) ----
    r["debt_service_usd_year"] = base["usd_allin"] * r["loan_usd"]          # bullet bond: interest only before year 7
    r["dsra_usd"] = r["debt_service_usd_year"] * p["dsra_months"] / 12
    r["dsra_vnd"] = base["vnd_allin"] * r["loan_vnd"] * p["dsra_months"] / 12
    r["cfads_min_usd"] = r["debt_service_usd_year"] * p["dscr_min"]
    r["wht_usd_project_year"] = r["wht_usd_year"] / n
    r["wht_vnd_project_year"] = base["wht"] * r["loan_vnd"]
    r["gap_no_bank_fee"] = base["vnd_allin"] - p["bank_rate"]
    r["hedge_share_of_cost"] = base["hedge"] / base["vnd_allin"]
    r["bond_vs_tcx_vnd_2025"] = B / 11000000
    r["recovery_rows"] = []
    for rec in (Fr("0.213"), p["recovery_rate"], Fr("0.656"), Fr("0.707"), Fr("0.795")):
        loss = r["loan_usd"] * (1 - rec)
        k = min(int(r["guaranteed_usd"] // loss), int(n))
        r["recovery_rows"].append({"rec": rec, "loss": loss, "absorbed": k,
                                   "first_loss_at": (k + 1) if k < n else None})
    return r


def run(path=None):
    a = load_assumptions(path)
    p = flat_params(a)
    return a, p, compute(p)


if __name__ == "__main__":
    a, p, r = run()
    for k, v in r.items():
        if k == "sc":
            for nm, s in v.items():
                print(nm, {kk: pct(vv) for kk, vv in s.items()})
        elif isinstance(v, list):
            for row in v:
                print("  ", {kk: (fmt(vv) if not isinstance(vv, int) else vv) for kk, vv in row.items()})
        elif isinstance(v, Fr):
            print(f"{k:28s} {fmt(v):>28s}   {pct(v) if abs(v) < 1 else ''}")
        else:
            print(f"{k:28s} {v}")
