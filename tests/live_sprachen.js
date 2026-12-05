'use strict';
/* Every page family in DE, EN and FR, on desktop and on a phone.
 *
 *   node tests/live_sprachen.js https://llb.sirhexalot.de
 *   node tests/live_sprachen.js http://127.0.0.1:8817
 *
 * The wording of the whole interface comes from `i18n/<sprache>.json` through
 * `web/texte-i18n.js`. This check walks the pages a player uses, in all three
 * languages, and fails on: a page that is not 200, the front controller's
 * error text, a raw translation key in the visible text, a missing text
 * payload, a JavaScript error, horizontal overflow on the phone, or a phone
 * without the menu button.
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const basis = (process.argv[2] || process.env.LLB_URL || 'https://llb.sirhexalot.de').replace(/\/$/, '');

// One entry per page family; `key` names the route table entry that differs
// between the languages.
const SEITEN = [
  { key: 'start', label: 'Start' },
  { key: 'karte', label: 'Karte' },
  { key: 'haendler', label: 'Händlerliste' },
  { key: 'gegenstandssuche', label: 'Gegenstandssuche' },
  { key: 'handwerk', label: 'Handwerk', suffix: { de: 'rezepte', en: 'recipes', fr: 'recettes' } },
  { key: 'set', label: 'Sets' },
  { key: 'titel', label: 'Titel' },
  { key: 'fraktion', label: 'Fraktionen' },
  { key: 'landmarke', label: 'Landmarken' },
  { key: 'instanz', label: 'Instanzen' },
  { key: 'abenteuer', label: 'Abenteuer' },
  { key: 'reise', label: 'Reise' },
  { key: 'vorkommen', label: 'Vorkommen' },
  { key: 'spielstand', label: 'Spielstand' },
  { key: 'suche', label: 'Suche', query: '?q=ring' },
  { key: 'boss', label: 'Bosse' }
];

const PFADE = {
  de: { start: '', karte: 'karte', haendler: 'haendler', gegenstandssuche: 'gegenstandssuche',
    handwerk: 'handwerk', set: 'set', titel: 'titel', fraktion: 'fraktion', landmarke: 'landmarke',
    instanz: 'instanz', abenteuer: 'abenteuer', reise: 'reise', vorkommen: 'vorkommen',
    spielstand: 'spielstand', suche: 'suche', boss: 'boss' },
  en: { start: '', karte: 'map', haendler: 'vendor', gegenstandssuche: 'item-search',
    handwerk: 'crafting', set: 'set', titel: 'title', fraktion: 'faction', landmarke: 'landmark',
    instanz: 'instance', abenteuer: 'adventure', reise: 'travel', vorkommen: 'resources',
    spielstand: 'progress', suche: 'search', boss: 'bosses' },
  fr: { start: '', karte: 'carte', haendler: 'marchand', gegenstandssuche: 'recherche-objets',
    handwerk: 'artisanat', set: 'ensemble', titel: 'titre', fraktion: 'faction', landmarke: 'site',
    instanz: 'instance', abenteuer: 'aventure', reise: 'voyage', vorkommen: 'ressources',
    spielstand: 'progression', suche: 'recherche', boss: 'bosses' }
};

function adresse(lang, seite) {
  const pfad = PFADE[lang][seite.key];
  const rest = seite.suffix ? (seite.suffix[lang] || seite.suffix) + '/' : '';
  return `/${lang}/${pfad ? pfad + '/' : ''}${rest}${seite.query || ''}`;
}

// A visible word that belongs to the interface but reached the page as a key
// instead of a text. Game values are not matched: they are English by design.
const ROH = /(^|\s)(menue_|filter_|gs_|hw_|rat_|sp_|vgl_|ru_|ab_|bl_)[a-z_]{2,}(\s|$)/;

async function pruefeSeite(page, pfad, fehler, lang, label) {
  const antwort = await page.goto(basis + pfad, { waitUntil: 'networkidle', timeout: 45000 }).catch((e) => e);
  const status = antwort && antwort.status ? antwort.status() : 0;
  const text = await page.evaluate(() => document.body ? document.body.innerText : '').catch(() => '');
  const fehlerttext = /Interner Fehler|Text fehlt in i18n/.test(text);
  const roh = ROH.test(text);
  const nutzlast = await page.evaluate(() => Boolean(window.MQL_TEXTE && window.MQL_TEXTE[document.documentElement.lang]))
    .catch(() => false);
  if (status !== 200 || fehlerttext || roh || !nutzlast) {
    fehler.push(`${lang} ${label}: Status ${status}, Fehlertext ${fehlerttext}, Rohschlüssel ${roh}, Textpaket ${nutzlast}`);
  }
}

(async () => {
  const browser = await chromium.launch();
  const fehler = [];
  try {
    for (const lang of ['de', 'en', 'fr']) {
      for (const seite of SEITEN) {
        const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
        const jsFehler = [];
        page.on('pageerror', (e) => jsFehler.push(String(e).slice(0, 140)));
        await pruefeSeite(page, adresse(lang, seite), fehler, lang, seite.label);
        if (jsFehler.length) { fehler.push(`${lang} ${seite.label}: JavaScript-Fehler ${jsFehler[0]}`); }
        await page.close();
      }
    }

    // The same pages on a phone: no sideways scrolling, menu reachable.
    for (const lang of ['de', 'en', 'fr']) {
      for (const seite of SEITEN) {
        const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
        await page.goto(basis + adresse(lang, seite), { waitUntil: 'networkidle', timeout: 45000 }).catch(() => {});
        const breite = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1).catch(() => true);
        const knopf = await page.locator('.menue-knopf').isVisible().catch(() => false);
        if (breite) { fehler.push(`${lang} ${seite.label}: Schulterbreite bei 390 px`); }
        if (!knopf) { fehler.push(`${lang} ${seite.label}: kein Menüknopf auf dem Telefon`); }
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
  if (fehler.length) {
    for (const zeile of fehler) { console.log('FEHLER ' + zeile); }
    throw new Error(fehler.length + ' Auffälligkeiten');
  }
  assert.equal(fehler.length, 0);
  console.log(`Sprachen mobil und Desktop: ${SEITEN.length} Seitentypen × DE/EN/FR in Ordnung (${basis})`);
})();
