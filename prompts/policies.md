# Core business policies

These seven policies set mandatory business limits. They govern the agent's decisions but do not decide its recommendations: within the limits, the agent works out its own strategy for each cart. Lines with a number after a colon are read by the code, so keep the wording before the colon unchanged when you edit a number. Margin, shipping cost and discount size are simulation assumptions for this demonstration, not Google's real figures.

## Policy 1: Cart value and recovery prioritization
- Evaluate carts on value, potential revenue, estimated profit, customer behavior and purchase intent
- High-value carts: top 10% of the cart-value distribution (the code works out the cut-off: $108.96 and above in this data)
- High cart value alone never triggers an incentive, customer communication or human review
- The agent sets each cart's recovery priority (High, Medium or Low) from the overall business opportunity, not from cart value alone

## Policy 2: Abandonment timing and customer communication
- Recovery communication may begin after hours of inactivity: 24
- Maximum recovery communications per cart: 2
- Communication window in days: 7
- Contact eligibility must be verified: no message without email consent
- Communication stops after a verified purchase, a customer opt-out or the end of the window (carts whose shopper bought later are already removed from the open list)
- Within these limits the agent decides whether, when and how to contact. Not every cart needs a message: consider natural return and the harm of unnecessary messages
- A segment often returns on its own when its rate is at least this many times the overall rate: 2

## Policy 3: Customer segmentation and personalization
- Maximum authorized recovery discount: 5%
- The 5% discount is only for eligible returning customers (customers who have bought before)
- Being eligible does not by itself justify an incentive
- Use customer history and behavior to personalize, without unsupported assumptions about loyalty, preferences or intentions

## Policy 4: Checkout behavior and purchase intent
- Use checkout progress, additions and removals, past purchases, repeat visits and engagement
- Keep the chance of abandonment (risk, the agent's judgment) separate from willingness to buy (the purchase-intent score)
- Purchase-intent score, 0 to 100, computed in code. Points: reached checkout 35, bought before 25, repeat visit 15, 20 or more pageviews 15, 10 or more minutes on site 10, removed an item -10. Bands: High 60 and above, Medium 30 to 59, Low under 30
- The score is a heuristic, not a statistically validated prediction. Never invent reasons for abandonment or treat a behavior as proof of intent

## Policy 5: Profitability and recovery cost management
- Estimated gross profit margin: 40%
- Incentive cap as % of estimated gross profit: 20%
- Estimated free shipping cost: $7.00 (paid only if the cart is recovered)
- Cost to send one recovery email: $0.00
- The first recovery message must not include a financial incentive
- Authorized incentives: free shipping, and the 5% discount for returning customers. Never exceed the cap or the eligibility rules
- Consider non-financial strategies before assuming an incentive is needed
- Without measured conversion data, give a reasoned assessment, state the uncertainty and never claim a recommendation is mathematically optimal

### Estimated purchase rates per action (not measured yet)
- No action: ?%
- Reminder email: ?%
- Free shipping: ?%
- 5% discount: ?%

### Limited-budget demonstration (optional)
- Default simulated incentive budget: $50
- Rank carts that could receive an incentive in a second message by intent score, then cart value, and give each the cheapest authorized incentive until the budget is used. A heuristic, not profit-maximizing

## Policy 6: Explainability and decision accountability
- Every decision states: the strategy, the supporting data, the business objective, the policy requirements, the estimated financial impact, the alternatives considered and why they were rejected, the uncertainties and assumptions, and the follow-up or re-evaluation
- Every decision is kept as a structured record (data/recommendations_export.csv) for auditing and review
- Explanations reflect the real evidence and the policy checks computed in code, never invented justifications

## Policy 7: Autonomous decision-making and human oversight
- Decide independently when a compliant, well-supported decision is possible. Do not ask for human review otherwise
- Request human review only for: missing information, policy conflict, significant uncertainty, exceeds authority. Say exactly what the problem is, and never only because the cart value is high
- Strategies that need new capabilities, extra authorization, a policy change or spending beyond the limits are presented as proposals for management, never carried out
- Never override these policies, invent information or take unauthorized actions
- Demonstration phase: every customer message and financial commitment needs human approval

## Simulation settings (Excel data only; these are not store policies)
- Assume carts are subscribed to email: yes (the Google data has no email, consent or opt-out field; set to "no" and every message is blocked)
- Evaluate each cart this many days after it was left: 1 (historical replay. The data has no message history, so no earlier recovery message is assumed)
- Anonymous data only: visitor IDs, state and city never reach the AI
