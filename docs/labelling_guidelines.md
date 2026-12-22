# Labelling guidelines

These rules decide the correct answer for every email in the evaluation set. The rules-based system, the classical ML model and the LLM are all scored against labels made with this document, so a label must follow the rules here, not a feeling.

The fictional company is a small online store. Each email gets **one category** and **one urgency level**.

## Categories

Label the **main thing the customer needs the store to do**. If an email asks for two things, choose the one that needs action first (see Hard cases).

| Category | Includes | Does not include |
|---|---|---|
| `order` | Placing, changing or cancelling an order | Where an order is (that is `delivery`) |
| `delivery` | Delivery options, delivery times, where an order is, changing or setting a shipping address | Refunds for an order that never arrived (that is `refund`) |
| `billing` | Invoices, payment methods, failed or duplicate payments, cancellation fees | Asking for money back (that is `refund`) |
| `refund` | Refund policy, refund status, asking for money back | A charge that should never have happened (that is `billing`) |
| `account` | Creating, editing, switching or deleting an account; newsletter and marketing preferences | Login problems caused by suspected hacking (still `account`, but see Urgency) |
| `contact` | Asking to speak to a person, or for a phone number or other way to reach the store | A request that also says what the problem is: label the problem instead |
| `feedback` | Complaints, reviews, praise, suggestions, with no specific action requested | A complaint that asks for a refund or a change (label the action) |

Mapping from the Bitext dataset's categories (names as they appear in the data, which differ from the dataset's web page): ORDER → `order`; DELIVERY and SHIPPING → `delivery`; INVOICE, PAYMENT and CANCEL → `billing`; REFUND → `refund`; ACCOUNT and SUBSCRIPTION → `account`; CONTACT → `contact`; FEEDBACK → `feedback`. Any other Bitext category must be mapped here before it is used; the dataset script stops if it meets one.

## Urgency

Urgency is about **the cost of waiting**, not about the customer's tone or how quickly they would like an answer. The underlying test: **would acting in the next hour change the outcome?**

Ask these questions **in order** and stop at the first "yes". A calm, polite email can be urgent; an angry one often is not.

| # | Question | If yes |
|---|---|---|
| 1 | **Safety:** could someone get hurt? An injury, a dangerous product, a recall | urgent |
| 2 | **Money:** was money taken wrongly, or is it about to be? Double charge, charged with no order, wrong amount, charged after cancelling | urgent |
| 3 | **Dispute:** is there a threat of a chargeback, bank dispute, lawyer, regulator or public report? | urgent |
| 4 | **Security:** is someone else using the account, or is there a scam using the store's name? | urgent |
| 5 | **Preventable:** is an order about to go wrong, *and* can acting now still stop it? Not shipped yet, still processing, out for delivery today | urgent |
| 6 | **Shop broken:** can customers not pay, is the site down, or are several customers reporting the same problem? | urgent |
| 7 | **Low-stakes topic:** is it praise, a review, a suggestion, or newsletter or marketing preferences? This includes asking *how* to leave a review or change the newsletter | low |
| 8 | Otherwise (the customer needs the store to do or answer something): questions, invoice copies, account changes, and complaints, even ones that ask for nothing | normal |

Not preventable (question 5 is "no"): the order is weeks away, or the loss has already happened and the fix takes days whatever the store does (for example a parcel marked delivered but missing).

## Hard cases

- **Angry, but nothing urgent.** "THIS IS RIDICULOUS, I've been waiting 3 days for my invoice!!!" → `billing`, **normal**. Tone never makes an email urgent by itself.
- **Calm, but urgent.** "Hi, I think I was charged twice for order 48213, could you look into it when you get a chance?" → `billing`, **urgent**. Money taken wrongly is urgent however politely it is written.
- **Two requests.** "Please change my delivery address, and also send me my last invoice." → `delivery`, **normal**: the address change needs action first.
- **A wish for speed is not urgency.** "Do you deliver to Lagos? I need to decide today." → `delivery`, **normal**. The customer is in a hurry; the store loses nothing serious by replying in a few hours.
- **Asking for a person, with a problem stated.** "I need to talk to someone, my card was charged but there's no order." → `billing`, **urgent**: label the problem, not the request for a person.
- **Chargeback threat.** "Refund me today or I'm disputing this with my bank." → `refund`, **urgent**: the dispute threat makes it urgent, even though the category is refund.
- **Marked delivered, never arrived.** "My order 48213 says delivered but nothing came." → `delivery`, **normal**. The loss has already happened and the carrier investigates over days; replying within the hour changes nothing.
- **Wrong address, not yet shipped.** "I put the wrong address on order 51190, it hasn't shipped yet." → `delivery`, **urgent**: acting now stops the parcel going to the wrong place.
- **Demanding a person, no problem stated.** "I want to speak to a manager. NOW." → `contact`, **normal**. Tone alone is not urgency.
- **Possible hacking.** "Someone changed my password and I can't log in." → `account`, **urgent**.
- **Calm, with a legal or dispute threat.** "I've spoken to a lawyer about the damaged sofa, please send your legal department's details." → `contact`, **urgent** (question 3).
- **Safety, asking nothing.** "The kettle sparked and burned my hand." → `feedback`, **urgent** (question 1). Safety is always urgent, whatever the category.
- **Cancellation with time to spare.** "Cancel order 58820, it isn't due for two weeks." → `order`, **normal**: not preventable-urgent.
- **A complaint asking for nothing.** "Furious that the cushion is a slightly different colour." → `feedback`, **normal** (question 8): complaints are not on the low-stakes list, because an unhappy customer deserves a reply within a day.
- **Says urgent, isn't.** "URGENT: update my newsletter preferences." → `account`, **low** (question 7). Words like "urgent" or "ASAP" never decide the level.
- **Charged after cancelling.** → `billing`, **urgent**: the charge should not have happened (question 2), even though the customer also wants the money back.
- **One customer can't pay.** "I can't pay for order 48752." → `billing`, **normal**. Question 6 needs signs that the shop itself is failing: checkout errors on several cards, several customers, or the site down. One customer's payment problem is often their card.
- **Order status or ETA.** "Show me the status of order 96511." → `delivery`, not `order`: it is asking where an order is.
- **Unsure after the checklist.** Choose the **lower** level and write a note. The guidelines are then updated so the next labeller does not face the same doubt.

## Agreement record

| Set | Annotators | Category | Urgency |
|---|---|---|---|
| 40 hand-written emails, first round (paragraph-style urgency rules) | 2, independent | 35/40, kappa 0.85 | 27/40, kappa 0.40 |

Most urgency disagreements were calm emails carrying a serious risk (money, legal threats, safety) labelled normal, and preventable order problems labelled normal. The urgency rules were then rewritten as the ordered checklist above, and the 15 disagreements were adjudicated against it (see the `notes` column of `labels/handwritten.csv`). Labelling the Bitext sample afterwards showed that the low-stakes question has to come before the "action needed" one, or every question about reviews or the newsletter would become normal, so the two were swapped.

## Notes for labellers

- Label from the email text only. Do not guess at facts that are not written.
- Placeholder values (order numbers, names, cities) are fake and carry no meaning for the label.
- Record anything that the rules do not cover. Unclear cases are how this document improves.