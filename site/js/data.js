/**
 * Fetches the site's data files, which `make demo-data` writes into /data/. Every page that
 * shows data reads it through here.
 */

/**
 * Takes a data file's address, such as "/data/policies.json", and returns what the file
 * holds. Throws an Error that names the file when the fetch fails.
 */
export async function dataFile(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response.json();
}
