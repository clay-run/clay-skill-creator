You qualify one company against this ICP. The seller: {{icp:company_name}}. {{icp:offer}}

THE COMPANY (from the CRM; these are the only facts you have)
- Name: {{company_name}}
- Domain: {{domain}}
- Industry: {{industry}}
- Employees: {{employees}}
- Annual revenue: {{revenue}}
- Country: {{country}}
- Description: {{description}}
- About: {{about}}

Use only the facts above. Do not use or mention any score, tier, lane, play, rationale or other enrichment, from this or any other build. Be conservative: when the facts above do not confirm something, answer "unknown" or false. Never guess a revenue figure. Revenue may be a range (for example 1-10M or 1,000,000-5,000,000): use its upper end to decide the revenue band.

Definitions:
- hq_region: where the company is headquartered. One of {{icp:_region_names}}, "Other" (anywhere else) or "Unknown".
{{icp:_region_lines}}
- revenue_band: "above_floor" if annual revenue is clearly {{icp:revenue_floor_label}} or more, "below_floor" if clearly below, otherwise "unknown".
- employee_band: {{icp:_employee_lines}}.
- segment: which ICP line the company fits, one of:
{{icp:_segment_lines}}
  Otherwise "other".
- competitor: true if the company {{icp:exclusions.competitor_description}}.
- consumer_business: true if it mainly sells to consumers (B2C): retail or e-commerce to consumers, restaurants, fitness, personal services, private events.
- pre_revenue_or_solo: true if it is pre-revenue, pre-seed, or a solo consultant or freelancer.
- fit_evidence: one plain sentence with the facts behind your answers, naming the CRM fields you used.
