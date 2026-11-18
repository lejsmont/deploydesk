# Late payment fees

DeployDesk charges two kinds of fee when an invoice stays unpaid. Neither
applies while a payment is still being collected, so a workspace pays no fee
during the dunning window. Each fee is charged in the workspace's billing
currency, as the Billing currencies policy sets it.

A failed-payment fee of 20 applies when a card or bank debit payment is still
unpaid at the end of the dunning window. The fee is added to the next invoice.
The Dunning policy sets how long that window lasts. The fee is 20 in the
billing currency: 20 US dollars for a workspace billed in USD, or 20 euros for
one billed in EUR.

A late fee applies to an invoice paid by bank transfer that is still unpaid 30
days after its due date. The fee is 1.5% of the unpaid amount, and it applies
once to each invoice. The Bank transfer payments policy sets the due date, and
says when an unpaid invoice makes the workspace read-only.

Support can explain why a fee was charged, and which payment it belongs to.
Only a billing specialist can waive a failed-payment fee or remove a late fee.
Support hands every such request off to a billing specialist, and does not
promise that a fee will be removed, even after the payment is made.
