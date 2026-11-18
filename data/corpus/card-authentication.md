# Card authentication

Some banks ask the cardholder to approve a card charge before they release the
payment. This can happen with any DeployDesk invoice paid by card. While the
bank waits for that approval, the charge is not complete, and the payment has
not yet reached DeployDesk.

When a bank asks for approval, DeployDesk emails the workspace owner a secure
link to the bank's own page. On that page, the bank asks the cardholder to
approve the charge. When the owner is not the cardholder, the bank's page says
what to do. Billing admins can see
that a charge is waiting, but only the owner receives the link, because payment
details are owner-controlled.

A charge that is not approved within 72 hours counts as a failed payment. From
then on, the Dunning policy applies to the invoice, as it does to any other
failed card payment. The 72 hours start when the bank asks for approval, not
when the invoice is issued.

If the cardholder approves the charge in time, the payment completes. If the
bank declines the charge, or the cardholder rejects it on the bank's page, the
charge fails at that moment. The Dunning policy then applies, without waiting
for the 72 hours to pass.

Support can explain why a bank asked for approval and where the owner finds the
email. Support cannot approve a charge, send a new link, or skip the bank's
check. Support hands requests to extend the 72 hours, or to treat a charge as
paid, off to a billing specialist.
