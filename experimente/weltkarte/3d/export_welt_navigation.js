// Export the visible landscape cards, including groups derived by the map app.
const { chromium } = require('playwright');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');

async function main() {
  const browser = await chromium.launch();
  let regions;
  try {
    const page = await browser.newPage();
    await page.goto(process.env.LLB_MAP_URL || 'https://llb.sirhexalot.de/de/karte/');
    await page.locator('#landschaften .landschaft-kachel[data-karte]').first().waitFor();
    regions = await page.locator('#landschaften .landschaft-gruppe').evaluateAll(sections =>
      sections.flatMap(section => {
        const name = section.querySelector('h3')?.textContent.trim();
        if (!name) return [];
        let group = null;
        const maps = [];
        for (const element of section.querySelectorAll('h4, .landschaft-kachel[data-karte]')) {
          if (element.matches('h4')) {
            group = element.textContent.trim();
          } else {
            const label = element.querySelector('strong')?.textContent.trim();
            if (label) maps.push({ karte: Number(element.dataset.karte), name: label, gruppe: group });
          }
        }
        return maps.length ? [{ name, maps }] : [];
      })
    );
  } finally {
    await browser.close();
  }
  if (!regions.length) throw new Error('No landscape cards extracted');
  const output = process.argv[2] || path.join(os.homedir(), '.cache', 'llb-weltkarte-3d', 'navigation-de.json');
  await fs.mkdir(path.dirname(output), { recursive: true });
  await fs.writeFile(output, JSON.stringify(regions, null, 2) + '\n');
  console.log(`${regions.length} sections, ${regions.reduce((count, region) => count + region.maps.length, 0)} cards: ${output}`);
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
