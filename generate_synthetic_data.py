import numpy as np
import pandas as pd
from pathlib import Path

RNG = np.random.default_rng(42)
N = 15000
OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(exist_ok=True)

states = ["Rajasthan","Maharashtra","Gujarat","Karnataka","Tamil Nadu","Delhi","Uttar Pradesh","Telangana"]
state_p = [0.14,0.18,0.13,0.13,0.10,0.08,0.14,0.10]
industries = ["Retail","Manufacturing","Trading","Services","Logistics","Food & Beverage","Textiles","Construction"]
industry_p = [0.19,0.15,0.18,0.16,0.09,0.08,0.08,0.07]
loan_types = ["Business Loan","Working Capital","Term Loan","LAP"]
loan_p = [0.45,0.25,0.20,0.10]
sources = ["Regular CIBIL","PAL CIBIL","GST"]
source_p = [0.58,0.22,0.20]
colenders = ["Direct","CoLender_A","CoLender_B","CoLender_C"]
colender_p = [0.45,0.20,0.20,0.15]

app_id = [f"APP{100000+i}" for i in range(N)]
customer_id = [f"CUST{200000+i}" for i in range(N)]

cibil = np.clip(RNG.normal(715, 65, N).round(), 520, 850).astype(int)
business_vintage = np.clip(RNG.gamma(shape=3.0, scale=18.0, size=N).round(), 3, 240).astype(int)

# Bureau variables with realistic correlation to CIBIL
util_base = 0.78 - (cibil - 520) / 600 + RNG.normal(0, 0.12, N)
credit_utilisation = np.clip(util_base, 0.03, 1.0)
active_loan_count = np.clip(RNG.poisson(3.5 + 2.5*credit_utilisation), 0, 18)
unsecured_loan_count = np.minimum(active_loan_count, np.clip(RNG.poisson(1.2 + 2.8*credit_utilisation), 0, 15))
active_loan_amount = np.clip(RNG.lognormal(mean=14.2, sigma=0.8, size=N), 50000, 40000000).round(0)
unsecured_ratio = np.clip(0.15 + 0.65*credit_utilisation + RNG.normal(0,0.10,N), 0.02, 0.95)
unsecured_loan_amount = np.minimum(active_loan_amount, (active_loan_amount*unsecured_ratio).round(0))

latent_risk = (
    0.018*(700-cibil) +
    1.8*(credit_utilisation-0.5) +
    0.025*(24-business_vintage) +
    0.13*unsecured_loan_count +
    RNG.normal(0,1.0,N)
)

# underwriting grade based on risk score
q = np.quantile(latent_risk, [0.30,0.62,0.84])
risk_grade = np.select(
    [latent_risk <= q[0], latent_risk <= q[1], latent_risk <= q[2]],
    ["A","B","C"],
    default="D"
)

writeoff_prob = 1/(1+np.exp(-(-4.7 + 0.9*(latent_risk))))
writeoff_flag = (RNG.random(N) < writeoff_prob).astype(int)

def window_dpd(base_shift):
    p = 1/(1+np.exp(-(-2.7 + 0.75*latent_risk + base_shift)))
    sever = RNG.choice([0,30,60,90,120], size=N, p=[0.56,0.20,0.12,0.08,0.04])
    return np.where(RNG.random(N)<p, sever, 0)

max_dpd_3m = window_dpd(-0.25)
max_dpd_6m = np.maximum(max_dpd_3m, window_dpd(0.0))
max_dpd_9m = np.maximum(max_dpd_6m, window_dpd(0.15))
max_dpd_12m = np.maximum(max_dpd_9m, window_dpd(0.25))

# Amounts and dates
sanctioned_amount = np.clip(RNG.lognormal(mean=13.7, sigma=0.65, size=N), 75000, 7500000).round(-3)
disbursement_ratio = np.clip(RNG.normal(0.96, 0.05, N), 0.70, 1.0)
disbursed_amount = (sanctioned_amount*disbursement_ratio).round(-3)

start = np.datetime64('2024-01-01')
end = np.datetime64('2025-12-31')
days = int((end-start)/np.timedelta64(1,'D'))
disbursal_date = start + RNG.integers(0, days+1, N).astype('timedelta64[D]')

application = pd.DataFrame({
    "app_id": app_id,
    "customer_id": customer_id,
    "risk_grade": risk_grade,
    "cibil_score": cibil,
    "business_vintage_months": business_vintage,
    "state": RNG.choice(states, N, p=state_p),
    "industry": RNG.choice(industries, N, p=industry_p),
    "loan_type": RNG.choice(loan_types, N, p=loan_p),
    "cibil_source": RNG.choice(sources, N, p=source_p),
    "colender_tag": RNG.choice(colenders, N, p=colender_p),
    "sanctioned_amount": sanctioned_amount.astype(int),
    "disbursed_amount": disbursed_amount.astype(int),
    "disbursal_date": pd.to_datetime(disbursal_date),
})

bureau = pd.DataFrame({
    "app_id": app_id,
    "active_loan_count": active_loan_count.astype(int),
    "active_loan_amount": active_loan_amount.astype(int),
    "unsecured_loan_count": unsecured_loan_count.astype(int),
    "unsecured_loan_amount": unsecured_loan_amount.astype(int),
    "credit_utilisation": np.round(credit_utilisation, 3),
    "writeoff_flag": writeoff_flag,
    "max_dpd_3m": max_dpd_3m.astype(int),
    "max_dpd_6m": max_dpd_6m.astype(int),
    "max_dpd_9m": max_dpd_9m.astype(int),
    "max_dpd_12m": max_dpd_12m.astype(int),
})

# Monthly performance up to Dec-2025, max 18 MOB
perf_rows = []
grade_risk = {"A": -1.1, "B": -0.3, "C": 0.5, "D": 1.2}
for i, row in application.iterrows():
    first_month = pd.Timestamp(row.disbursal_date).to_period('M').to_timestamp('M')
    months_avail = max(1, min(18, (pd.Timestamp('2025-12-31').to_period('M') - first_month.to_period('M')).n + 1))
    principal = float(row.disbursed_amount)
    g = grade_risk[row.risk_grade]
    bureau_r = latent_risk[i]
    max_dpd_so_far = 0
    for mob in range(1, months_avail+1):
        snap = first_month + pd.offsets.MonthEnd(mob-1)
        scheduled_runoff = min(0.93, mob / max(12, months_avail+6))
        os_amt = max(0.0, principal * (1 - scheduled_runoff) * RNG.normal(1.0,0.025))
        p_dq = 1/(1+np.exp(-(-3.0 + 0.85*g + 0.18*mob/6 + 0.28*bureau_r)))
        if RNG.random() < p_dq:
            dpd = int(RNG.choice([15,30,60,90,120], p=[0.25,0.30,0.20,0.15,0.10]))
        else:
            dpd = 0
        max_dpd_so_far = max(max_dpd_so_far, dpd)
        perf_rows.append((row.app_id, snap.date(), int(round(os_amt,-2)), dpd, max_dpd_so_far, mob))

loan_performance = pd.DataFrame(perf_rows, columns=["app_id","snapshot_date","current_os","dpd","max_dpd","mob"])

application.to_csv(OUT/"application.csv", index=False)
bureau.to_csv(OUT/"bureau.csv", index=False)
loan_performance.to_csv(OUT/"loan_performance.csv", index=False)

print("Created:")
for p in [OUT/"application.csv", OUT/"bureau.csv", OUT/"loan_performance.csv"]:
    print(f" - {p} ({p.stat().st_size/1024/1024:.2f} MB)")
print("\nShapes:")
print("application", application.shape)
print("bureau", bureau.shape)
print("loan_performance", loan_performance.shape)
print("\nRisk grade distribution:")
print(application.risk_grade.value_counts(normalize=True).sort_index().round(3))
print("\nCurrent 30+ DPD rate by grade (latest snapshot per loan):")
latest = loan_performance.sort_values('snapshot_date').groupby('app_id').tail(1).merge(application[['app_id','risk_grade']], on='app_id')
print((latest.assign(dpd30=latest.dpd>=30).groupby('risk_grade').dpd30.mean()).round(3))
