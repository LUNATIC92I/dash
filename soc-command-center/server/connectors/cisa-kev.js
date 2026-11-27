'use strict';
/**
 * CISA Known Exploited Vulnerabilities catalog.
 * Official public JSON feed — no API key. Documented at:
 * https://www.cisa.gov/known-exploited-vulnerabilities-catalog
 */
const { httpRequest } = require('../lib/util');

const FEED = 'https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json';

module.exports = {
  id: 'cisa-kev',
  name: 'CISA KEV Catalog',
  homepage: 'https://www.cisa.gov/known-exploited-vulnerabilities-catalog',
  requiresKey: false,
  envKey: null,
  intervalMs: 6 * 60 * 60 * 1000, // catalog updates a few times per week; 6h is polite
  async fetch() {
    const d = await httpRequest(FEED, { timeoutMs: 30000 });
    if (!d || !Array.isArray(d.vulnerabilities)) throw new Error('Unexpected KEV payload');
    const vulns = d.vulnerabilities
      .slice()
      .sort((a, b) => (b.dateAdded || '').localeCompare(a.dateAdded || ''))
      .map((v) => ({
        cve: v.cveID,
        vendor: v.vendorProject,
        product: v.product,
        name: v.vulnerabilityName,
        description: v.shortDescription,
        dateAdded: v.dateAdded,
        dueDate: v.dueDate,
        ransomware: v.knownRansomwareCampaignUse === 'Known',
        cwes: v.cwes || [],
        action: v.requiredAction,
        reference: `https://nvd.nist.gov/vuln/detail/${v.cveID}`,
        source: 'CISA KEV',
      }));
    return {
      events: [], iocs: [], vulns, adversaries: [],
      meta: { catalogVersion: d.catalogVersion, dateReleased: d.dateReleased, total: d.count },
    };
  },
};
