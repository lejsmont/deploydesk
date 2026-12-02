/**
 * Reads manifest.json, and writes the one count that pages take from it: how many policy
 * documents DeployDesk has today. `make demo-data` writes that file with the site's other
 * data files, so the count follows the policy documents each time it runs, and no page
 * holds it.
 *
 * The deep dive "Review, if switched on" and the page "How DeployDesk is tested" both show
 * the count, beside figures that were measured on fewer policy documents.
 *
 * What a test can read:
 * - data-policy-documents: the count of policy documents.
 */
import {dataFile} from "./data.js";
import {setText} from "./text.js";
import {count} from "./words.js";

/** Returns what manifest.json holds. Throws an Error that names the file when it can't be fetched. */
export function loadManifest() {
  return dataFile("/data/manifest.json");
}

/**
 * Takes what manifest.json holds, and writes its count of policy documents into each
 * element under `root` that is marked data-policy-documents.
 */
export function showPolicyDocuments(root, manifest) {
  for (const place of root.querySelectorAll("[data-policy-documents]")) setText(place, count(manifest.policy_documents));
}
