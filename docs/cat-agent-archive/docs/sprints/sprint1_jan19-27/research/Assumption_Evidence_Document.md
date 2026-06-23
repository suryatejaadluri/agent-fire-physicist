# Assumption & Pain Point Evidence Document
## CAT Ops Autopilot - Wildfire Claims

**Created:** 2026-01-23
**Purpose:** 3-5 highly relevant evidence pieces per assumption/pain point with relevance descriptions

---

# ASSUMPTION EVIDENCE

## P1: Triage WITHOUT Satellite Imagery Works

**Assumption:** Reasonable and effective claims triaging can be done using alternative EO data sources WITHOUT waiting for clear satellite imagery.

### Evidence 1: Smoke/Cloud Interference is Real Problem
**Source:** [NOAA/ESRI - Satellite Imagery Gaps During Wildfires](https://www.esri.com/about/newsroom/arcnews/as-wildfires-raged-satellite-imagery-and-gis-helped-fill-in-information-gaps)
> "With the fires in Los Angeles, there was a massive data gap. Agencies couldn't fly because of the persistent high winds, and they couldn't see through the smoke or as the fires burned during the night."

**Relevance:** This confirms that traditional optical imagery fails during active fires. Our rule-based approach using fire perimeters and building data could fill this gap during the critical first 24-48 hours.

### Evidence 2: Current Best Satellites Still Have 90-Minute Lag
**Source:** [XPRIZE - Space-Based Wildfire Detection](https://www.xprize.org/news/eyes-in-the-sky-the-power-of-space-based-wildfire-detection)
> "Current best-in-class space-based satellites can take up to 90 minutes to orbit, downlink and process data, leading to lag times during which a fire can grow exponentially."

**Relevance:** Even with modern satellites, there's inherent delay. A system using pre-positioned building footprints + real-time fire perimeters from ground/aerial sources could be faster than satellite-dependent approaches.

### Evidence 3: SAR Technology Validates "Through Smoke" is Valuable
**Source:** [ICEYE Wildfire Insights](https://www.iceye.com/solutions/insurance/wildfire-insights)
> "SAR is unaffected by clouds, smoke, or the time of day, providing an opportunity for round-the-clock near-real-time wildfire monitoring... delivering building damage assessments within 24 hours."

**Relevance:** ICEYE's SAR success proves insurers value "before clear imagery" solutions. Our approach can complement or precede SAR by using public data available immediately during the fire.

### Evidence 4: Traditional On-Site Inspections Take Weeks
**Source:** [The Insurer - Wildfire Protection Gap](https://www.theinsurer.com/viewpoint/reducing-the-wildfire-protection-gap/)
> "When assessing property damage from wildfires, insurers have typically relied upon on-site inspections often conducted weeks post-event, or needed to manually scan aerial imagery—a laborious and time-consuming process."

**Relevance:** The current baseline is weeks, not hours. Even a rule-based system with moderate accuracy could dramatically improve triage timing compared to waiting for on-site inspections.

---

## M1: Data Ingestion Delays = PAIN KILLER

**Assumption:** The delay in getting damage data into claims workflows is a critical pain point that VPs would pay to solve.
**Status:** VALIDATED (High Confidence)

### Evidence 1: 7 in 10 LA Fire Survivors Still Displaced After 1 Year
**Source:** [CalMatters - LA Fire Insurance Delays](https://calmatters.org/economy/2026/01/insurance-after-los-angeles-fires/)
> "Seven in 10 L.A. fire survivors have yet to return home, some in part because of insurance claim delays. In Altadena, 65% of residents are still in temporary housing."

**Relevance:** This is devastating evidence that delays have real human impact. Insurers face regulatory scrutiny and reputation damage - creating strong buyer motivation for faster triage tools.

### Evidence 2: State Farm Investigation Launched Due to Delays
**Source:** [FOX LA - State Farm Wildfire Claim Delays](https://www.foxla.com/news/la-county-investigation-state-farm-wildfire-claim-delays)
> "LA County opened an investigation of State Farm following reports that the company delayed, underpaid and denied valid insurance claims... handling more than 13,500 claims related to the Eaton and Palisades fires."

**Relevance:** Regulatory investigations prove this is a critical pain point. Insurers will pay for solutions that help them avoid regulatory penalties and investigations.

### Evidence 3: Claims Volume Overwhelms Infrastructure
**Source:** [AdjusterPro - CAT vs Daily Claims](https://adjusterpro.com/daily-claims-vs-cat-claims/)
> "The massive spike in claims overwhelms the capacity of local staff adjusters. They still have to meet deadlines regardless of adjuster count. Failure can result in penalties in the multimillions."

**Relevance:** Insurers face a structural problem: CAT events create 10x volume spikes but they can't 10x staff instantly. Automated triage tools directly address this scaling challenge.

### Evidence 4: Adjuster Had Heart Attack from Claims Load
**Source:** [Property Insurance Coverage Law Blog - Adjuster Challenges](https://www.propertyinsurancecoveragelaw.com/blog/challenges-facing-independent-catastrophe-adjusters/)
> "During deposition, the independent catastrophe adjuster said he had asked to have his claims load reduced. Management did not or could not do this. Eventually, he had a heart attack."

**Relevance:** Adjuster burnout is real and documented. Tools that help prioritize and triage claims reduce adjuster burden - a compelling value proposition for insurers concerned about workforce retention.

### Evidence 5: Hurricane Ida - 35% Claims Still Open After 1 Year
**Source:** [AdjusterPro](https://adjusterpro.com/daily-claims-vs-cat-claims/)
> "Hurricane Ida resulted in 460,709 insurance claims filed. By August 2022, almost a year later, only 65% were paid and closed—leaving 161,269 claims still being worked."

**Relevance:** This isn't a one-off problem - it's systemic across all CAT events. A solution that works for wildfire also works for hurricanes, floods, etc. - expanding our market.

---

## M2: No Existing Solution Fully Solves This

**Assumption:** Current solutions don't provide real-time triaging without clear imagery.
**Status:** VALIDATED WITH NUANCE

### Evidence 1: ICEYE is Closest but Binary Only
**Source:** [ICEYE Wildfire Insights](https://www.iceye.com/solutions/insurance/wildfire-insights)
> "ICEYE's building damage assessment delivers output with a binary classification of structural damage ('destroyed'/'undamaged') per location within 24 hours."

**Relevance:** ICEYE validates the market exists but only does binary classification. Our system could add granular triage levels (total loss, major damage, minor, unaffected) and prioritization logic.

### Evidence 2: Cape Analytics Focuses on Pre-Event Risk, Not Claims
**Source:** [Cape Analytics](https://capeanalytics.com/)
> "CAPE Analytics uses AI to produce detailed data on vegetation density, roof material, and proximity to surrounding structures... for underwriting decisions."

**Relevance:** Cape is the largest player but focused entirely on underwriting, not post-event claims triage. This is a different market segment we're targeting.

### Evidence 3: Current Process Still Requires Manual Map Review
**Source:** [Claims Journal - Wildfire Claims](https://www.claimsjournal.com/news/national/2025/09/02/332689.htm)
> "Workflows often produce unstructured outputs (visual maps, PDF reports), necessitating manual claims manager interpretation. The crucial triage step often remains a manual process relying on human map review."

**Relevance:** Even with all existing tools, the triage decision is still manual. Our system could automate the actual prioritization decision, not just provide data.

### Evidence 4: No One Does Structured CMS Output
**Source:** [Guidewire Integration Challenges](https://www.guidewire.com/resources/insurance-technology-faq/insurance-data-management)
> "For insurance IT teams, seamlessly integrating third party data with core systems can be challenging. Legacy technology and disconnected systems complicate data integration."

**Relevance:** Competitors output maps/PDFs, not CMS-ready data. Direct Guidewire/Duck Creek integration is a differentiation opportunity.

---

## M5: Buyers Will Pay for Speed

**Assumption:** Insurance companies will pay meaningful amounts for a solution that accelerates claims triage.
**Status:** To Validate (Evidence suggests YES)

### Evidence 1: 40% Cost Reduction Possible with Automation
**Source:** [Business Money - Claims Automation ROI](https://www.business-money.com/announcements/how-can-claims-automation-maximize-roi-and-reduce-operational-costs/)
> "AI-powered claims automation can reduce operational costs by up to 40% while increasing productivity and processing speed."

**Relevance:** Clear ROI numbers make the business case easy. If we can demonstrate even 10-20% cost reduction, the sale becomes straightforward.

### Evidence 2: Zurich Reduced Claim Processing to 13 Minutes
**Source:** [Future Processing - Claims Automation](https://www.future-processing.com/blog/claims-process-automation/)
> "Zurich UK has reduced the time it takes to process a claim down to 13 minutes."

**Relevance:** Industry leaders are already investing heavily in speed. This proves willingness to pay and validates our value proposition.

### Evidence 3: Customer Satisfaction Increases 35 Points with Fast Resolution
**Source:** [VCA Software - Automated Claims Processing](https://vcasoftware.com/automated-claims-processing/)
> "J.D. Power indicates customer satisfaction scores increase by 35 points when claims are resolved within one week compared to longer timeframes."

**Relevance:** Fast claims = happy customers = better retention = more premium revenue. This gives insurers a revenue upside argument, not just cost savings.

### Evidence 4: $145B Insured Losses in 2025 - Insurers Need Solutions
**Source:** [Travelers - CAT Technology Investment](https://www.travelers.com/resources/business-topics/insuring/catastrophe-losses-demand-faster-insurance-claim-response)
> "With insured catastrophe losses regularly exceeding $100 billion each year, insurance carriers that invest in advanced claim technologies are resolving claims faster."

**Relevance:** The problem is massive and growing. Insurers are actively seeking solutions - this is a "hair on fire" problem with budget allocation.

### Evidence 5: 6-12 Month ROI Typical for Claims Automation
**Source:** [Strada - Claims Automation Guide](https://www.getstrada.com/blog/insurance-claims-automation)
> "Insurers usually see ROI within 6 to 12 months after adopting insurance claims automation, driven by reduced manual effort, faster settlements, lower fraud losses."

**Relevance:** Fast ROI means easier procurement decisions. We can position as a quick win, not a multi-year transformation project.

---

# PAIN POINT EVIDENCE

## PAIN 1: Multiple Adjuster Handoffs

### Evidence 1: Claim Transferred When Exceeds Authority Limit
**Source:** [Bulldog Adjusters - Why Adjusters Change](https://bulldogadjusters.com/why-did-my-insurance-company-change-adjusters-on-me/)
> "Each adjuster has an authority limit. Once the insurance company sees the claim may exceed their initial estimate, they will need to transfer it to an adjuster with more authority."

**Relevance:** Better upfront triage could assign claims to the RIGHT adjuster from the start, reducing handoffs and delays.

### Evidence 2: New Adjuster Has to Start from Scratch
**Source:** [Bulldog Adjusters](https://bulldogadjusters.com/why-did-my-insurance-company-change-adjusters-on-me/)
> "When your insurance company switches your adjuster, it disrupts continuity. The new adjuster has to start from scratch, getting up to speed on your claim."

**Relevance:** Our system could provide adjuster-ready claim packages with all relevant data, reducing ramp-up time when handoffs do occur.

### Evidence 3: Information Loss at Each Handoff
**Source:** [Decerto - Digital Claims Management](https://www.decerto.com/post/digital-first-claims-management-a-guide-to-team-organization)
> "In traditional processes, a claim gets passed from data entry to junior adjuster to specialist to senior reviewer. With each handoff, the risk of information loss and delay increased."

**Relevance:** Automated triage with structured data maintains continuity across handoffs - directly addressing this pain point.

---

## PAIN 2: Manual/Slow Damage Assessment Process

### Evidence 1: On-Site Inspections Take Weeks
**Source:** [The Insurer](https://www.theinsurer.com/viewpoint/reducing-the-wildfire-protection-gap/)
> "Insurers have typically relied upon on-site inspections often conducted weeks post-event, or needed to manually scan aerial imagery—a laborious process."

**Relevance:** Automated GIS-based assessment could replace or prioritize which properties need on-site inspection, reducing delay from weeks to hours.

### Evidence 2: Manual Processes are Error-Prone and Expensive
**Source:** [Guidewire - Claims Challenges](https://www.guidewire.com/resources/blog/technology/13-ways-to-revolutionize-claims-management-for-p-and-c-insurance)
> "P&C insurers face challenges including the prevalence of manual processes which makes data processing time-consuming, expensive, and prone to errors."

**Relevance:** Our automated approach directly addresses error-prone manual processes with consistent, rule-based assessments.

### Evidence 3: Lack of Straight-Through Processing
**Source:** [Guidewire](https://www.guidewire.com/resources/blog/technology/13-ways-to-revolutionize-claims-management-for-p-and-c-insurance)
> "The lack of full automation for straight-through processing (STP) increases operational costs and leaves insurers more vulnerable to human error."

**Relevance:** Our system could enable STP for clear-cut cases (e.g., property definitely destroyed based on fire perimeter + building footprint overlap).

---

## PAIN 3: Data Fragmentation Across Systems

### Evidence 1: Legacy Systems Create Bottlenecks
**Source:** [Guidewire - Legacy Transformation](https://www.guidewire.com/resources/insurance-technology-faq/how-can-legacy-system-transformation-benefit-the-insurance-industry)
> "Legacy systems often create bottlenecks, relying on outdated, manual processes and siloed data."

**Relevance:** Our system could serve as an integration layer - pulling from multiple data sources (fire perimeters, building data, weather) and outputting unified, CMS-ready data.

### Evidence 2: Third-Party Data Integration is Challenging
**Source:** [Guidewire - Integration Data Manager](https://www.guidewire.com/resources/blog/technology/simplify-integrations-and-data-governance-with-new-integration-data-manager)
> "For insurance IT teams, seamlessly integrating third party data with core systems can be challenging due to legacy technology and disconnected systems."

**Relevance:** We can differentiate by offering pre-built integrations with major CMS platforms (Guidewire, Duck Creek) - solving the integration pain.

---

*Document compiled from web research and Reddit analysis on 2026-01-23*


---

# REDDIT EVIDENCE (Direct from Adjusters & Policyholders)


## P1: Satellite/Imagery Delays

### 1. Lemonade Insurance - Warning and Support...
- **Subreddit:** r/Insurance
- **Engagement:** 60 upvotes, 94 comments
- **URL:** https://reddit.com/r/Insurance/comments/1e5mx8c/lemonade_insurance_warning_and_support/
- **Summary:** Hi everyone! I’m dealing with a frustrating situation with Lemonade Insurance and want to warn others about this provider. If you’re facing similar issues, I hope this helps.

Here’s what happened:

I...

### 2. Dispute Over Rodent Damage Claim on Toyota Highlander Hybrid...
- **Subreddit:** r/Insurance
- **Engagement:** 0 upvotes, 79 comments
- **URL:** https://reddit.com/r/Insurance/comments/17vhboa/dispute_over_rodent_damage_claim_on_toyota/
- **Summary:** Hi  r/insurance community,  
  
I'm in a complex situation with my  2019 Toyota Highlander Hybrid and could use some advice. The issue began when my car displayed warning signs on the dash, indicati...

### 3. State Farm Fire Claim payment delayed- need advice...
- **Subreddit:** r/Insurance
- **Engagement:** 10 upvotes, 43 comments
- **URL:** https://reddit.com/r/Insurance/comments/1iihzaw/state_farm_fire_claim_payment_delayed_need_advice/
- **Summary:** We were in the process of moving and had about half of our belongings (over 100 boxes) in a storage unit. The facility had a massive fire, and everything in our unit had smoke/water damage and smells ...


## M1: Adjuster Overwhelm

### 1. Regarding the Future Direction of This Community: Proposal to Make Thi...
- **Subreddit:** r/adjusters
- **Engagement:** 186 upvotes, 109 comments
- **URL:** https://reddit.com/r/adjusters/comments/1jlw5iy/regarding_the_future_direction_of_this_community/
- **Summary:** Fellow Adjusters,

Over the past several months, I've noticed a significant increase in posts from homeowners and policyholders seeking advice in our community. While I understand the need for insuran...

### 2. PSA: Get a DashCam, Signed Your Auto Claims adjuster ...
- **Subreddit:** r/Insurance
- **Engagement:** 175 upvotes, 89 comments
- **URL:** https://reddit.com/r/Insurance/comments/1i25hpp/psa_get_a_dashcam_signed_your_auto_claims_adjuster/
- **Summary:** 
For the love of God, I should be a salesman for how many times I’ve repeated this. Get a mother effin DashCam. If you’ve posted here before and been denied liability by the other party there is no re...

### 3. I hate my job :-(...
- **Subreddit:** r/adjusters
- **Engagement:** 68 upvotes, 133 comments
- **URL:** https://reddit.com/r/adjusters/comments/1lwhr19/i_hate_my_job/
- **Summary:** Hey guys,

So, i had never worked in insurance before, but really wanted a WFH job so my friend told me to go for it.

I ended up getting a commercial auto claims adjuster role with Aunt Flo &amp; her...


## M1: Claims Processing Delays

### 1. At fault driver is filing a personal injury claim against me...
- **Subreddit:** r/InsuranceClaims
- **Engagement:** 701 upvotes, 192 comments
- **URL:** https://reddit.com/r/InsuranceClaims/comments/1lw6vd0/at_fault_driver_is_filing_a_personal_injury_claim/
- **Summary:** I was involved in a car accident in July of 2023. I was going through an intersection (I had right of way with no stop sign) and a guy in a pick up truck pulled up to the stop sign and ran through it ...

### 2. Regarding the Future Direction of This Community: Proposal to Make Thi...
- **Subreddit:** r/adjusters
- **Engagement:** 186 upvotes, 109 comments
- **URL:** https://reddit.com/r/adjusters/comments/1jlw5iy/regarding_the_future_direction_of_this_community/
- **Summary:** Fellow Adjusters,

Over the past several months, I've noticed a significant increase in posts from homeowners and policyholders seeking advice in our community. While I understand the need for insuran...

### 3. I fucking hate claims...
- **Subreddit:** r/adjusters
- **Engagement:** 80 upvotes, 138 comments
- **URL:** https://reddit.com/r/adjusters/comments/1fplg40/i_fucking_hate_claims/
- **Summary:** I am about 3 months in and I absolutely hate this job. I come from a completely different background and thought I could handle it. It’s not even the customers. Surprisingly I haven’t had too many bad...


## M5: Faster Settlement Demand

### 1. McKinsey Report...
- **Subreddit:** r/adjusters
- **Engagement:** 3 upvotes, 126 comments
- **URL:** https://reddit.com/r/adjusters/comments/1cp8xdu/mckinsey_report/
- **Summary:** https://www.erisa-claims.com/library/Berardinelli%20article.pdf


I'm curious to know how many of you have read or even heard of the Allstate McKinsey report. For those who haven't, it's a revealing d...

### 2. Lawyer settlement number does not match what insurance paid out....
- **Subreddit:** r/Insurance
- **Engagement:** 29 upvotes, 69 comments
- **URL:** https://reddit.com/r/Insurance/comments/1l5y9o3/lawyer_settlement_number_does_not_match_what/
- **Summary:** Hi everyone, I would like some advice....My lawyer sent me a docu-sign requesting me to initial and sign to finalize the settlement so i they get the check deposited to my account.  The docusign shows...

### 3. Claims handling 2027...
- **Subreddit:** r/adjusters
- **Engagement:** 35 upvotes, 59 comments
- **URL:** https://reddit.com/r/adjusters/comments/1mtvhvc/claims_handling_2027/
- **Summary:** Narrator: Imagine walking into the office in 2027. Claims are no longer buried in paper trails and fragmented systems. Instead, technology works hand in hand with the professional.

[Scene opens in a ...


## PAIN: Multiple Adjuster Handoffs

### 1. Please share your day in the life of a Claims Adjuster...
- **Subreddit:** r/adjusters
- **Engagement:** 17 upvotes, 69 comments
- **URL:** https://reddit.com/r/adjusters/comments/1jaikie/please_share_your_day_in_the_life_of_a_claims/
- **Summary:** As a newbie looking for a career in claims adjusting, I've done some research on what the day-to-day looks like before applying to jobs. For folks who work as desk adjusters, how different is this fro...

### 2. Auto claims adjuster rant ...
- **Subreddit:** r/adjusters
- **Engagement:** 47 upvotes, 41 comments
- **URL:** https://reddit.com/r/adjusters/comments/1hhjpy5/auto_claims_adjuster_rant/
- **Summary:** I’m a different person since I’ve started adjusting a year ago and not in a good way. I’ve dealt with crazy volume all year, non stop calls, texts, emails, voicemails, etc and I realize that’s normal ...

### 3. My company started doing new reviews and I’m kind irritated at how min...
- **Subreddit:** r/Insurance
- **Engagement:** 25 upvotes, 37 comments
- **URL:** https://reddit.com/r/Insurance/comments/jfmp9v/my_company_started_doing_new_reviews_and_im_kind/
- **Summary:** Not sure if the flair is right, but anyway I’m a claims adjuster on the property &amp; casualty side. i have about 2 and a half years in. 
My company kinda goes overkill on reviews, or at least my dep...


## PAIN: Manual Process Frustrations

### 1. State Farm denied my renters policy 4 weeks after I paid in full becau...
- **Subreddit:** r/Insurance
- **Engagement:** 20 upvotes, 166 comments
- **URL:** https://reddit.com/r/Insurance/comments/1j3by5s/state_farm_denied_my_renters_policy_4_weeks_after/
- **Summary:** My husband and I are in the process of moving across the country for work. We sold our house for a really good job opportunity and are renting temporarily until we get settled and our house closes bef...

### 2. Finally made the move out of adjusting...
- **Subreddit:** r/adjusters
- **Engagement:** 98 upvotes, 76 comments
- **URL:** https://reddit.com/r/adjusters/comments/1i4f7uj/finally_made_the_move_out_of_adjusting/
- **Summary:** I'd been doing auto claims with SF for 2.5 years and basically was burned out. When open positions to other departments such as estimatics, TL, etc.  were posted internally I applied but was stonewall...

### 3. So, you have chosen violence......
- **Subreddit:** r/adjusters
- **Engagement:** 108 upvotes, 58 comments
- **URL:** https://reddit.com/r/adjusters/comments/1pynqlg/so_you_have_chosen_violence/
- **Summary:** Log into my system at 6:30am...I have 16 voicemails from the same person all on Sunday. 

I got the claim on Friday, attempted contact but claimant did not have voicemail set up. Fine..no big deal.

E...

