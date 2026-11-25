/** Show a synthetic record field through the same text helper as the site. */
import {setText} from "/js/text.js";

window.accountMarkupRan = 0;
window.accountRecord = {
  name: '<img src="/__plants__/missing.png" onerror="window.accountMarkupRan++">'
    + '<script>window.accountMarkupRan++</script><b>Account name</b>',
};
const field = setText(document.querySelector("#account-field"), window.accountRecord.name);
if (new URLSearchParams(location.search).has("add-element")) {
  // why: Leave the text correct so only the check for a created element catches this.
  field.append(document.createElement("b"));
}
