# Answer accuracy (company-filter setting)

Reader: claude-sonnet-5-6 on each method's top 5 company-filter results (ORACLE: the gold pages). Judge: claude-sonnet-5-6, labels CORRECT / PARTIAL / WRONG / NOT_FOUND.

## Coverage

| Method | answered | judged |
|---|---:|---:|
| A | 60/60 | 60/60 |
| B | 60/60 | 60/60 |
| C1 | 60/60 | 60/60 |
| C2 | 60/60 | 60/60 |
| D | 60/60 | 60/60 |
| E | 60/60 | 60/60 |
| ORACLE | 60/60 | 60/60 |

## Overall

| Method | n | correct | partial | wrong | not found |
|---|---:|---:|---:|---:|---:|
| A | 60 | 67% | 2% | 0% | 32% |
| B | 60 | 67% | 3% | 2% | 28% |
| C1 | 60 | 68% | 3% | 2% | 27% |
| C2 | 60 | 80% | 2% | 0% | 18% |
| D | 60 | 72% | 2% | 2% | 25% |
| E | 60 | 77% | 3% | 0% | 20% |
| ORACLE | 60 | 98% | 0% | 2% | 0% |

## Text questions

| Method | n | correct | partial | wrong | not found |
|---|---:|---:|---:|---:|---:|
| A | 19 | 63% | 5% | 0% | 32% |
| B | 19 | 58% | 0% | 0% | 42% |
| C1 | 19 | 58% | 11% | 0% | 32% |
| C2 | 19 | 68% | 5% | 0% | 26% |
| D | 19 | 68% | 0% | 0% | 32% |
| E | 19 | 58% | 11% | 0% | 32% |
| ORACLE | 19 | 100% | 0% | 0% | 0% |

## Table questions

| Method | n | correct | partial | wrong | not found |
|---|---:|---:|---:|---:|---:|
| A | 25 | 80% | 0% | 0% | 20% |
| B | 25 | 88% | 4% | 0% | 8% |
| C1 | 25 | 64% | 0% | 4% | 32% |
| C2 | 25 | 76% | 0% | 0% | 24% |
| D | 25 | 56% | 4% | 4% | 36% |
| E | 25 | 84% | 0% | 0% | 16% |
| ORACLE | 25 | 96% | 0% | 4% | 0% |

## Chart questions

| Method | n | correct | partial | wrong | not found |
|---|---:|---:|---:|---:|---:|
| A | 16 | 50% | 0% | 0% | 50% |
| B | 16 | 44% | 6% | 6% | 44% |
| C1 | 16 | 88% | 0% | 0% | 12% |
| C2 | 16 | 100% | 0% | 0% | 0% |
| D | 16 | 100% | 0% | 0% | 0% |
| E | 16 | 88% | 0% | 0% | 12% |
| ORACLE | 16 | 100% | 0% | 0% | 0% |

## Counts (correct / partial / wrong / not found)

| Method | all (60) | text (19) | table (25) | chart (16) |
|---|---|---|---|---|
| A | 40 / 1 / 0 / 19 | 12 / 1 / 0 / 6 | 20 / 0 / 0 / 5 | 8 / 0 / 0 / 8 |
| B | 40 / 2 / 1 / 17 | 11 / 0 / 0 / 8 | 22 / 1 / 0 / 2 | 7 / 1 / 1 / 7 |
| C1 | 41 / 2 / 1 / 16 | 11 / 2 / 0 / 6 | 16 / 0 / 1 / 8 | 14 / 0 / 0 / 2 |
| C2 | 48 / 1 / 0 / 11 | 13 / 1 / 0 / 5 | 19 / 0 / 0 / 6 | 16 / 0 / 0 / 0 |
| D | 43 / 1 / 1 / 15 | 13 / 0 / 0 / 6 | 14 / 1 / 1 / 9 | 16 / 0 / 0 / 0 |
| E | 46 / 2 / 0 / 12 | 11 / 2 / 0 / 6 | 21 / 0 / 0 / 4 | 14 / 0 / 0 / 2 |
| ORACLE | 59 / 0 / 1 / 0 | 19 / 0 / 0 / 0 | 24 / 0 / 1 / 0 | 16 / 0 / 0 / 0 |

## Gold page in context vs not

| Method | gold in context | labels when in context | labels when not in context | correct without gold in context |
|---|---:|---|---|---|
| A | 37 | CORRECT 36, NOT_FOUND 1 | CORRECT 4, PARTIAL 1, NOT_FOUND 18 | 4: fb_00723, fb_00720, fb_01290, fb_00956 |
| B | 41 | CORRECT 36, PARTIAL 1, NOT_FOUND 4 | CORRECT 4, PARTIAL 1, WRONG 1, NOT_FOUND 13 | 4: fb_01319, fb_00723, fb_00720, fb_01290 |
| C1 | 38 | CORRECT 37, WRONG 1 | CORRECT 4, PARTIAL 2, NOT_FOUND 16 | 4: fb_00995, fb_00723, fb_00720, fb_00464 |
| C2 | 43 | CORRECT 43 | CORRECT 5, PARTIAL 1, NOT_FOUND 11 | 5: fb_00995, fb_00723, fb_00720, fb_01290, fb_00464 |
| D | 41 | CORRECT 40, WRONG 1 | CORRECT 3, PARTIAL 1, NOT_FOUND 15 | 3: fb_00723, fb_00720, fb_01964 |
| E | 43 | CORRECT 42, NOT_FOUND 1 | CORRECT 4, PARTIAL 2, NOT_FOUND 11 | 4: fb_01319, fb_00723, fb_00720, fb_00464 |
| ORACLE | 60 | CORRECT 59, WRONG 1 | – | 0 |

## Label overrides (results/label_overrides.json)

Metrics above use the final label; the judge check below uses the judge's own label.

| method | id | judge label | final label |
|---|---|---|---|
| A | fb_01911 | WRONG | CORRECT |
| B | fb_01911 | CORRECT | CORRECT |
| C2 | fb_01911 | CORRECT | CORRECT |
| E | fb_01911 | WRONG | CORRECT |
| ORACLE | fb_01911 | CORRECT | CORRECT |

## Judge check: 15 random judged answers (seed 0)

| # | method | id | question | gold | answer | judge label |
|---:|---|---|---|---|---|---|
| 1 | C2 | fb_00720 | What drove gross margin change as of the FY2022 for American Express? If gross margin is not a useful metric for a company like this, then please state that and explain why. | Performance is not measured through gross margin | Gross margin is not a useful metric for American Express. It is a payments, card-issuing and lending business, and its results are presented as revenues net of interest expense, with no cost of goods sold or gross profit line shown. More relevant measures include total revenues net of interest expense (up 25% to $52,862 million in FY2022), provisions for credit losses and net income ($7.5 billion vs. $8.1 billion in FY2021). | CORRECT |
| 2 | ORACLE | fb_00464 | Is Boeing's business subject to cyclicality? | Yes, Boeing's business is subject to cyclicality due to its exposure to the airline industry which is a cyclical industry. | Yes. Boeing says it depends heavily on commercial airlines, and that the airline industry has historically been cyclical and very competitive, with significant profit swings. A significant deterioration in the economy, the airline industry or major customers' finances could reduce orders, revenues, profitability, cash flows and backlog. | CORRECT |
| 3 | C2 | fb_01911 | What was MGM's interest coverage ratio using FY2022 Adjusted EBIT as the numerator and annual Interest Expense as the denominator? | As adjusted EBIT is negative, coverage ratio is zero | About -3.25x, meaning earnings did not cover interest. This assumes Adjusted EBIT, which is not reported, equals Adjusted EBITDAR less D&A and rent: $3,497,254K - $3,482,050K - $1,950,566K = -$1,935,362K, divided by interest expense of $594,954K. | CORRECT |
| 4 | A | fb_01981 | Was American Express able to retain card members during 2022? | Yes | NOT FOUND | NOT_FOUND |
| 5 | C1 | fb_00563 | From FY21 to FY22, excluding Embedded, in which AMD reporting segment did sales proportionally increase the most? | Data Center | Data Center, with revenue up 64% from FY21 to FY22 (versus Gaming up 21% and Client down 10%) | CORRECT |
| 6 | D | fb_00685 | Are Best Buy's gross margins historically consistent (not fluctuating more than roughly 2% each year)? If gross margins are not a relevant metric for a company like this, then please state that and explain why. | Yes, the margins have been consistent, there has been a minor decline of 1.1% in gross margins between FY2022 and FY2023. | NOT FOUND | NOT_FOUND |
| 7 | D | fb_00995 | What are the major products and services that AMD sells as of FY22? | AMD sells server microprocessors (CPUs) and graphics processing units (GPUs), data processing units (DPUs), Field Programmable Gate Arrays (FPGAs), and Adaptive System-on-Chip (SoC) products for data centers; CPUs, accelerated processing units (APUs) that integrate CPUs and GPUs, and chipsets for desktop and notebook personal computers; discrete GPUs, and semi-custom SoC products and development services; and embedded CPUs, GPUs, APUs, FPGAs, and Adaptive SoC products. | As of FY22, AMD sells: - **Processors and graphics:** x86 CPUs and GPUs (standalone or incorporated into APUs), chipsets, data center and professional GPUs, and embedded processors - **Custom and adaptive products:** semi-custom SoCs, FPGAs, Adaptive SoCs and data processing units (DPUs) - **Services and IP:** microprocessor and SoC development services and technology, and occasional sales or licensing of parts of its IP portfolio | CORRECT |
| 8 | C2 | fb_01290 | Who are the primary customers of Boeing as of FY2022? | Boeing's primary customers as of FY2022 are a limited number of commercial airlines and the US government. The US government accounted for 40% of Boeing's total revenues in FY2022. | The pages provided point to two main groups: the U.S. government (89% of Boeing Defense, Space & Security (BDS) revenue in FY2022, including foreign military sales) and commercial aircraft customers, apparently airlines (Boeing Commercial Airplanes (BCA) segment revenue of $25,867 million). These pages do not explicitly rank Boeing's customers company-wide. | CORRECT |
| 9 | ORACLE | fb_00216 | Does Verizon have a reasonably healthy liquidity profile based on its quick ratio for FY 2022? If the quick ratio is not relevant to measure liquidity, please state that and explain why. | No. The quick ratio was approximately 0.54 for Verizon. It indicated that Verizon does not have a healthy liquidity profile. | No. Verizon's liquidity looks weak on this measure, with an FY 2022 quick ratio of about 0.54x: (cash $2,605M + net receivables $24,506M) / current liabilities $50,171M. This is below 1.0x and down from about 0.57x in FY 2021, so quick assets cover only a little over half of current liabilities. The ratio is relevant as a short-term liquidity test, but the balance sheet alone does not show operating cash flow or available credit, so it is not a complete assessment. | CORRECT |
| 10 | C1 | fb_01911 | What was MGM's interest coverage ratio using FY2022 Adjusted EBIT as the numerator and annual Interest Expense as the denominator? | As adjusted EBIT is negative, coverage ratio is zero | About 0.03x, taking Adjusted EBIT as Adjusted EBITDAR less depreciation and amortization: ($3,497,254K − $3,482,050K) = $15,204K, divided by $594,954K interest expense. The release does not report Adjusted EBIT, so this is a derived measure that still excludes $1,950,566K of rent expense; deducting rent as well would make the ratio negative (about −3.25x). | WRONG |
| 11 | D | fb_01079 | What are major acquisitions that AMCOR has done in FY2023, FY2022 and FY2021? | Amcor completed these acquisitions during FY2023: -100% equity interest of a flexibles manufacturing company in the Czech Republic - 100% equity interest in a medical device packaging manufacturing site in Shanghai, China. -acquisition of a New Zealand-based leading manufacturer of state-of-the-art, automated protein packaging machines. | NOT FOUND | NOT_FOUND |
| 12 | C2 | fb_00799 | Has AMCOR's quick ratio improved or declined between FY2023 and FY2022? If the quick ratio is not something that a financial analyst would ask about a company like this, then state that and explain why. | The quick ratio has slightly improved from 0.67 times to 0.69 times between FY 2023 and FY 2022.(3.4% jump) | Improved slightly, from about 0.67x in FY2022 to 0.69x in FY2023, calculated as (current assets − inventories) ÷ current liabilities. It remains below 1.0x. The stricter version, (cash + trade receivables) ÷ current liabilities, also improved, from about 0.53x to 0.57x. | CORRECT |
| 13 | D | chart_15 | What were Johnson & Johnson MedTech's worldwide Vision sales in Q4 2022 (in $ millions)? | $1,145 million | $1,145 million | CORRECT |
| 14 | B | chart_08 | As of December 31, 2022, how much of AES's recourse debt matures in 2025 (in $ millions)? | $900 million | $900 million | CORRECT |
| 15 | D | fb_01351 | How much has the effective tax rate of American Express changed between FY2021 and FY2022? | The effective tax rate for American Express has changed/dropped from 24.6% in FY 2021 to 21.6% in FY 2022. | The effective tax rate decreased by 3.0 percentage points, from 24.6% in FY2021 to 21.6% in FY2022. | CORRECT |

## Judge vs numeric cross-check disagreements (37)

| method | id | type | judge | numeric | gold numbers | answer numbers |
|---|---|---|---|---|---|---|
| A | fb_01079 | text | NOT_FOUND | none | -100%, - 100% | $121 million |
| A | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, 19.4%, 18.5%, $95 million, $776 million |
| A | fb_00757 | text | PARTIAL | none | 16% | 10 |
| A | fb_01290 | text | CORRECT | none | 40% | $25,867 million, $23,162 million |
| A | fb_00956 | text | CORRECT | none | 1.3% | 1.2%, $93,775 million, $94,943 million, 14.1%, $20,878 million, $17,941 million, $7.81, $6.73 |
| A | fb_00382 | table | CORRECT | none | 90% | $3,142 million, $3.1 billion, $1,295 million, $203 million |
| A | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 million |
| B | fb_00799 | table | PARTIAL | none | 0.67 times, 0.69 times, 3.4% | 0.53x, 0.57x, $2,710M, $5,103M, $2,564M, $4,476M, 1.0x |
| B | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, $2,732M, $12,861M, 19.4%, 18.5%, $2,820M, $2,725M, $14,544M, $14,694M |
| B | fb_01290 | text | CORRECT | none | 40% | 89%, ($23,162 million, 33%, ($17,611 million, $9,560 million, $25,867 million |
| B | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.1 billion |
| B | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 million, $17,099 million, 12.5% |
| C1 | fb_01079 | text | NOT_FOUND | none | -100%, - 100% | $121 million |
| C1 | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, 19.4%, 18.5%, $95 million, $150 million, $776 million |
| C1 | fb_00494 | text | PARTIAL | match | 737, 787 | 737, 31, 9, 3, 767, 3, 777, 747, 787 |
| C1 | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.1 billion |
| C1 | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, ($136,835 million, 62%, ($37,141 million |
| C2 | fb_01079 | text | NOT_FOUND | none | -100%, - 100% | $121 million |
| C2 | fb_01290 | text | CORRECT | none | 40% | (89%, $25,867 million |
| C2 | fb_00494 | text | PARTIAL | match | 737, 787 | 737, 31, 9, 747, 3, 767, 3, 777, 787 |
| C2 | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.14 billion, $1,294,630 thousand, $203,136 thousand |
| C2 | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 million |
| D | fb_01290 | text | CORRECT | none | 40% | 41% |
| D | fb_00669 | text | NOT_FOUND | none | 19 | 68.2%, 67.3%, 0.9, 4.1%, 1.3%, 0.1%, $63,920 million, $63,854 million |
| D | fb_00382 | table | CORRECT | none | 90% | $3.14 billion, ($3,142,308 thousand, $1.3 billion, $203 million |
| D | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 million |
| E | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, 19.4%, 18.5%, $95 million, $2,820 million, $2,725 million, $150 million, $776 million |
| E | fb_01290 | text | PARTIAL | none | 40% | 89%, $23,162 million, $25,867 million, ($13,567 million, ($12,167 million, ($4,484 million, ($4,038 million |
| E | fb_00494 | text | PARTIAL | match | 737, 787 | 737, 31, 9, 747, 767, (3, 777, (3, 787 |
| E | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.1 billion |
| E | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 million |
| ORACLE | fb_01079 | text | CORRECT | none | -100%, - 100% | $59 million, $60 million, $45 million |
| ORACLE | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, 19.4%, 18.5%, $2,820 million, $2,725 million, $14,544 million, $14,694 million |
| ORACLE | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.14 billion |
| ORACLE | fb_00601 | text | CORRECT | none | 12, 28 | 23.9%, 23.5% |
| ORACLE | fb_00606 | text | CORRECT | none | 12, 28 |  |
| ORACLE | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23.1 billion, 16.9%, $136,835 million, $107,434 million, 28.3%, $379,680 million, 67.7%, ($149,796 million |

## Examples

- [chart_03](examples/answer_chart_03.md): chart: pixels right, text not found
- [fb_10420](examples/answer_fb_10420.md): table: text right, pixels not found
- [fb_01319](examples/answer_fb_01319.md): no question has E right with both B and C2 wrong; E right where C2 is not (B is right)

## Numeric cross-check verdicts (all answers, judged or not)

| Method | n | match | some | none | no answer | n/a |
|---|---:|---:|---:|---:|---:|---:|
| A | 60 | 21 | 3 | 7 | 18 | 11 |
| B | 60 | 22 | 3 | 6 | 17 | 12 |
| C1 | 60 | 22 | 5 | 4 | 15 | 14 |
| C2 | 60 | 28 | 4 | 4 | 10 | 14 |
| D | 60 | 26 | 4 | 4 | 14 | 12 |
| E | 60 | 26 | 5 | 4 | 12 | 13 |
| ORACLE | 60 | 34 | 4 | 7 | 0 | 15 |
