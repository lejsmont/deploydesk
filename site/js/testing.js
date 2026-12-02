/**
 * Fills the page "How DeployDesk is tested" with the one figure it takes from the site's
 * data files: how many policy documents DeployDesk has today, from manifest.json.
 *
 * Every other figure is written in the page's own HTML, from the dated reports, and a test
 * holds each to its report's line. So this script writes no other word and no other figure.
 *
 * It sets data-page-state on the element that the page marks data-source-page: "ready" once
 * the count is written, or "failed" when manifest.json couldn't load. Then the page shows
 * the line it marks data-load-error, and hides each line that needs the count.
 *
 * What a test can read:
 * - data-policy-documents: the count of policy documents, as manifest.js writes it.
 */
import {fillDeepDive} from "./example.js";
import {loadManifest, showPolicyDocuments} from "./manifest.js";

const page = document.querySelector("[data-source-page]");

// why: fillDeepDive sets the page's state and shows the line marked data-load-error, which
// is all this page needs too, though it is no deep dive.
fillDeepDive(page, async () => showPolicyDocuments(page, await loadManifest()));
