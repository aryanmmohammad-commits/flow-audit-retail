# The $252K hiding in the exchange rate

**Method in action — applied to a public dataset.**
*Dataset: Maven Analytics "Global Electronics Retailer" (free, public). Every number below is reproducible from the script in this repository.*

---

### The pain

A business sells in five currencies. **$25.5M of its $54.7M in revenue — 46.6% — is booked in EUR, GBP, CAD, and AUD.** Before any of it can appear in a board report, it has to be consolidated back into one currency: USD. And there, in a step most people treat as mechanical, sits a quiet decision that moves real money: *which exchange rate do you use?*

### Why it persists

Currency conversion looks like plumbing, so it gets treated like plumbing. The common shortcut is to apply a single period-end rate to a whole year of transactions — one number, one formula, done. It feels harmless. No system flags it, because every system is doing exactly what it was told. The error isn't in any one place; it's in the *seam* between the moment of sale and the moment of reporting. That is precisely the kind of gap no single system owns — and so no one measures it.

### The method

The same discipline behind everything Spatium Flow builds: **reconcile the systems against each other, find the unexplained variance, and price it.**

1. **Align** the raw sales, product, and exchange-rate files into clean, typed models.
2. **Build** line-level revenue (quantity × list price) for all 61,672 order lines.
3. **Reconcile** consolidated USD two ways — at the *transaction-date* spot rate (the correct policy under revenue-recognition standards) versus a single *year-end* rate (the shortcut).
4. **Price** the difference.

### The finding

| Currency | True revenue (USD) | Misstated by |
|---|--:|--:|
| EUR | $11,212,577 | $126,169 |
| GBP | $6,982,514 | $52,237 |
| AUD | $2,666,047 | $45,791 |
| CAD | $4,630,427 | $28,280 |
| **Net** | | **$252,477** |

Using a year-end rate instead of transaction-date rates **misstates reported revenue by $252,477** over the period — and moves more than **$1M** ($1,010,863 gross) of revenue between accounting periods at the line level. Not lost cash; *mis-stated truth*. The number on the board report is wrong by a quarter of a million dollars, and nothing in the stack would ever tell you.

The fix is unglamorous and exact: **recognise revenue at the transaction-date spot rate.** Reconcile, and the gap closes.

### A second seam: the year-end cutoff

There is a second place where revenue lands in the wrong column — not the wrong *currency*, the wrong *period*. **389 orders, worth $355,340, are ordered in one fiscal year but delivered in the next.** Under a delivery-based (control-transfer) recognition policy, that revenue belongs to the delivery year, not the order year. Booked at order date, it overstates the year that is closing and understates the one beginning.

This one is reported as revenue *at risk* of period misclassification, not a definitive error — because whether it is wrong depends on the recognition policy the business actually uses. It is never added to the $252,477; they are different kinds of finding.

And here is the sharp edge: **78% of December orders carry no delivery date at all.** December is exactly when a year-end cutoff matters most, and it is precisely the month we cannot test. The missing delivery dates below are not only an operational blind spot — they make the highest-risk revenue-recognition question unanswerable.

### What the audit also showed

A real audit reports what is sound, not only what is broken — that is what makes it trustworthy:

- **Margins are healthy.** Every product carries a 49–67% gross margin; none is sold at or below cost. No margin leakage.
- **Referential integrity is clean.** No orphaned product or store keys, no duplicate line items.
- **Transaction sanity is clean.** No impossible lead times (a delivery before its order), no non-positive quantities, no missing currencies, no orders predating their store's opening.
- **The visibility gap.** 79% of order lines carry no delivery date. As shown above, this is not only an unmeasurable delivery SLA — it is what blocks the year-end cutoff test. A reporting blind spot worth closing.

### Reproduce it yourself

This is the point. The finding isn't asserted — it's **falsifiable**. Download the Maven "Global Electronics Retailer" dataset into `data/raw/`, then:

```bash
pip install -r requirements.txt
python run_audit.py data/raw
```

You will get the same $252,477. That is the whole philosophy: *give me real data, and I'll show you the gap — then show you my work so you can check it.*

### Honest scope

This is a retail dataset, so this is a **currency-consolidation** finding, not a CRM-to-billing reconciliation. It demonstrates the method — reconcile, find the variance, price it — on real, messy, multi-currency data. The same discipline, pointed at CRM, contracts, billing, and commissions, is what Flow Audit does.

---

*— By Aryan Mohammaddoost. Wishing you clarity and sustained focus.*
