/* Epic story view.
 *
 * A view of its own: the chain, book, station and implication data comes from
 * the schema-3 catalogue through MQL_EPIK_DATEN, and MQL_EPIK_KAPITEL applies
 * the character's imported progress. The map app only lends its map, markers
 * and detail pane. No chapter, variant or implication is guessed here.
 */
(function () {
	'use strict';

	var t = window.MQL_T || function (key) { return key; };
	var daten = null;
	var host = null;
	var offen = {};        // folded groups and books
	var stationZ = [];

	function modul() { return window.MQL_EPIK_KAPITEL; }
	function istFertig(quest) {
		return !!(host && host.status && host.status(quest).lage === 'fertig');
	}
	function istLaufend(quest) {
		return !!(host && host.status && host.status(quest).lage === 'laufend');
	}
	function aktualisiereZustand() {
		stationZ = daten && modul() ? modul().zustand(daten, istFertig, istLaufend) : [];
	}
	function istPrologBuch(buch) { return buch.kind === 'prologue'; }
	function stationRows(station) {
		return (station.members || []).map(function (id) { return daten.quests[id]; }).filter(Boolean);
	}
	function trefferSet() {
		var begriff = host && host.suche ? host.suche() : '';
		if (!begriff || !begriff.trim()) { return null; }
		var alle = Object.keys(daten.quests).map(function (id) { return daten.quests[id]; });
		var satz = {};
		host.filtere(alle, true).forEach(function (q) { satz[q.i] = true; });
		return satz;
	}
	function lageFilter() {
		return host && host.filterLage ? host.filterLage() : 'alle';
	}

	function stationFortschritt(indices) {
		var gesamt = 0, erledigt = 0;
		(indices || []).forEach(function (index) {
			var s = daten.stationen[index];
			if (!s || !s.counts_progress) { return; }
			gesamt += 1;
			if (stationZ[index] && stationZ[index].erledigt) { erledigt += 1; }
		});
		return { erledigt: erledigt, gesamt: gesamt };
	}
	function gruppenIndices(gruppe) {
		var indices = [];
		(gruppe.buecher || []).forEach(function (buch) {
			(buch.stationen || []).forEach(function (index) { indices.push(index); });
		});
		return indices;
	}
	function gruppeFortschritt(gruppe) {
		var z = stationFortschritt(gruppenIndices(gruppe));
		if (z.gesamt) { return z.erledigt + '/' + z.gesamt; }
		var anzahl = 0;
		(gruppe.buecher || []).forEach(function (buch) {
			anzahl += (buch.stationen || []).length + (buch.seiten || []).length;
		});
		return String(anzahl);
	}
	function buchFortschritt(buch) {
		var z = stationFortschritt(buch.stationen || []);
		if (z.gesamt) { return z.erledigt + '/' + z.gesamt; }
		return String((buch.stationen || []).length + (buch.seiten || []).length);
	}

	function stationPasst(station, index, suchSatz, lage) {
		if (suchSatz && !(station.members || []).some(function (id) { return suchSatz[id]; })) {
			return false;
		}
		if (lage !== 'alle') {
			if (!station.counts_progress) { return false; }
			var z = stationZ[index] || {};
			if (lage === 'erledigt') { return !!z.erledigt; }
			if (lage === 'laufend') { return !!(z.laufend && !z.erledigt); }
			if (lage === 'offen') { return !z.erledigt && !z.laufend; }
			if (lage === 'machbar') { return false; }
		}
		return true;
	}
	function seitePasst(quest, suchSatz, lage) {
		if (lage !== 'alle') { return false; }
		if (suchSatz && !suchSatz[quest.i]) { return false; }
		return true;
	}

	function leseKopf(name, anzahl, offenJetzt, umschalten, klasse) {
		var li = document.createElement('li');
		li.className = 'abschnitt ' + (klasse || '') + (offenJetzt ? '' : ' zu');
		var text = document.createElement('span');
		text.textContent = (offenJetzt ? '▾ ' : '▸ ') + name;
		li.appendChild(text);
		var zahl = document.createElement('span');
		zahl.className = 'stufe';
		zahl.textContent = anzahl;
		li.appendChild(zahl);
		li.addEventListener('click', umschalten);
		return li;
	}

	function leseStatus(li, lage, titel) {
		var symbol = { fertig: ['✓', 'filter_erledigt'], laufend: ['◐', 'filter_laufend'], offen: ['○', 'filter_offen'] }[lage];
		if (!symbol) { return; }
		var marke = document.createElement('span');
		marke.className = 'listen-status status-' + lage;
		marke.textContent = symbol[0];
		marke.setAttribute('aria-hidden', 'true');
		marke.title = t(symbol[1]);
		li.appendChild(marke);
		var standText = document.createElement('span');
		standText.className = 'visuell-versteckt';
		standText.textContent = t(symbol[1]) + ': ';
		li.appendChild(standText);
	}

	function aktiveKlasse(li, quest, station) {
		if (!host.gewaehlt) { return; }
		var gewaehlt = host.gewaehlt();
		if (!gewaehlt) { return; }
		if (gewaehlt.i === quest.i) { li.classList.add('aktiv'); return; }
		if (station && (station.members || []).indexOf(gewaehlt.i) >= 0) { li.classList.add('aktiv'); }
	}

	function leseStation(gruppe, buch, index) {
		var station = daten.stationen[index];
		if (!station) { return null; }
		var rows = stationRows(station);
		var rep = modul().waehleZeile(rows) || rows[0];
		if (!rep) { return null; }
		var z = stationZ[index] || {};
		var prolog = !station.counts_progress || !!rep.pr;
		var li = document.createElement('li');
		li.dataset.id = rep.i;
		li.dataset.station = String(index);
		var lage = prolog ? null : (z.erledigt ? 'fertig' : (z.laufend ? 'laufend' : 'offen'));
		li.className = prolog ? 'offen' : (z.erledigt ? 'erledigt' : 'offen');
		if (lage && !(lage === 'offen' && !host.status(rep).status)) { leseStatus(li, lage, null); }
		var name = document.createElement('span');
		name.className = 'qname';
		var titel = modul().kapitelName(rep);
		name.textContent = titel;
		if (!prolog) {
			var instanz = rows.filter(function (q) { return q.ri === 1; }).map(function (q) {
				return String(q.n || '').replace(/^(?:Instanz|Instance)\s*:\s*/i, '');
			}).filter(function (wert) {
				return wert && titel.toLowerCase().indexOf(wert.toLowerCase()) < 0;
			});
			if (instanz.length) {
				var teil = document.createElement('span');
				teil.className = 'vermerk instanz-teil';
				teil.textContent = t('mit_instanz') + ': ' + instanz.join(' · ');
				name.appendChild(teil);
			}
			if (z.impliziert) {
				var kette = document.createElement('span');
				kette.className = 'vermerk aus-kette';
				kette.textContent = t('epik_aus_kette');
				name.appendChild(kette);
			}
		}
		li.appendChild(name);
		if (rep.l) {
			var stufe = document.createElement('span');
			stufe.className = 'stufe';
			stufe.textContent = t('stufe') + ' ' + (rep.ls ? '~' + rep.l : rep.l);
			li.appendChild(stufe);
		}
		aktiveKlasse(li, rep, station);
		li.addEventListener('click', function () { host.waehle(rep); });
		rows.forEach(function (q) { if (host.merkeZeile) { host.merkeZeile(q.i, li); } });
		return li;
	}

	function leseSeite(quest) {
		var lage = host.status(quest);
		var prolog = !!quest.pr;
		var li = document.createElement('li');
		li.dataset.id = quest.i;
		li.className = prolog ? 'offen' : (lage.lage === 'fertig' ? 'erledigt' : 'offen');
		if (!prolog) {
			if (lage.nichtGezahlt || quest.ro === 'side') { li.classList.add('nicht-gezaehlt'); }
			if (lage.status) { leseStatus(li, lage.status, null); }
		}
		var name = document.createElement('span');
		name.className = 'qname';
		name.textContent = quest.n;
		if (!prolog) {
			var neben = document.createElement('span');
			neben.className = 'vermerk nebeninhalt';
			neben.textContent = t('nebeninhalt');
			name.appendChild(neben);
		}
		li.appendChild(name);
		if (quest.l) {
			var stufe = document.createElement('span');
			stufe.className = 'stufe';
			stufe.textContent = t('stufe') + ' ' + (quest.ls ? '~' + quest.l : quest.l);
			li.appendChild(stufe);
		}
		aktiveKlasse(li, quest, null);
		li.addEventListener('click', function () { host.waehle(quest); });
		if (host.merkeZeile) { host.merkeZeile(quest.i, li); }
		return li;
	}

	function zeichneBuchInhalt(ziel, buch, bb) {
		if (istPrologBuch(buch)) {
			var hinweis = document.createElement('li');
			hinweis.className = 'listen-hinweis schwach';
			hinweis.textContent = t('prolog_hinweis');
			ziel.appendChild(hinweis);
		}
		bb.stationen.forEach(function (index) {
			var li = leseStation(null, buch, index);
			if (li) { ziel.appendChild(li); }
		});
		if (bb.seiten.length) {
			if ((buch.stationen || []).length) {
				var kopf = document.createElement('li');
				kopf.className = 'epik-seiten-kopf';
				kopf.textContent = t('nebeninhalt');
				ziel.appendChild(kopf);
			}
			bb.seiten.forEach(function (quest) { ziel.appendChild(leseSeite(quest)); });
		}
	}

	function sichtbaresBuch(gruppe, buch, suchSatz, lage) {
		var stationen = [], seiten = [];
		(buch.stationen || []).forEach(function (index) {
			var station = daten.stationen[index];
			if (station && stationPasst(station, index, suchSatz, lage)) { stationen.push(index); }
		});
		(buch.seiten || []).forEach(function (id) {
			var quest = daten.quests[id];
			if (quest && seitePasst(quest, suchSatz, lage)) { seiten.push(quest); }
		});
		return { buch: buch, stationen: stationen, seiten: seiten };
	}

	function zeichneGruppe(gruppe, suchSatz, lage, eingegrenzt) {
		var buecher = [];
		(gruppe.buecher || []).forEach(function (buch) {
			var bb = sichtbaresBuch(gruppe, buch, suchSatz, lage);
			if (bb.stationen.length || bb.seiten.length) { buecher.push(bb); }
		});
		if (eingegrenzt && !buecher.length) { return []; }
		var aufgeklappt = offen[gruppe.name] === true || eingegrenzt;
		var kopf = leseKopf(gruppe.name, gruppeFortschritt(gruppe), aufgeklappt, function () {
			offen[gruppe.name] = !aufgeklappt;
			zeichnen();
		}, 'epik-band');
		var inhalt = [kopf];
		if (!aufgeklappt) { return inhalt; }
		var kinder = document.createElement('ul');
		kinder.className = 'epik-buecher';
		buecher.forEach(function (bb) {
			var buch = bb.buch;
			if (buch.kind !== 'arc') {
				var schluessel = gruppe.name + '|' + buch.name;
				var buchOffen = offen[schluessel] === true || eingegrenzt;
				var buchKopf = leseKopf(buch.name, buchFortschritt(buch), buchOffen, (function (schluessel, buchOffen) {
					return function () {
						offen[schluessel] = !buchOffen;
						zeichnen();
					};
				})(schluessel, buchOffen), 'epik-buch');
				kinder.appendChild(buchKopf);
				if (!buchOffen) { return; }
				zeichneBuchInhalt(kinder, buch, bb);
			} else {
				zeichneBuchInhalt(kinder, buch, bb);
			}
		});
		if (kinder.childElementCount) { inhalt.push(kinder); }
		return inhalt;
	}

	function sichtbareZeilen(suchSatz, lage) {
		var rows = [];
		(daten.gruppen || []).forEach(function (gruppe) {
			(gruppe.buecher || []).forEach(function (buch) {
				var bb = sichtbaresBuch(gruppe, buch, suchSatz, lage);
				bb.stationen.forEach(function (index) {
					var station = daten.stationen[index];
					var mitglieder = stationRows(station);
					var ohneInstanz = mitglieder.filter(function (q) { return q.ri !== 1; });
					(ohneInstanz.length ? ohneInstanz : mitglieder.slice(0, 1)).forEach(function (q) { rows.push(q); });
				});
				bb.seiten.forEach(function (q) { rows.push(q); });
			});
		});
		return rows;
	}

	function zeichnen() {
		if (!host || !daten) { return; }
		aktualisiereZustand();
		if (host.titel) { host.titel(daten.name); }
		var ziel = host.liste;
		ziel.textContent = '';
		var suchSatz = trefferSet();
		var lage = lageFilter();
		var eingegrenzt = !!(suchSatz || (lage && lage !== 'alle'));
		if (host.setzeTreffer) { host.setzeTreffer(sichtbareZeilen(suchSatz, lage)); }
		(daten.gruppen || []).forEach(function (gruppe) {
			zeichneGruppe(gruppe, suchSatz, lage, eingegrenzt).forEach(function (node) { ziel.appendChild(node); });
		});
		if (!ziel.childElementCount) {
			var leer = document.createElement('li');
			leer.className = 'listen-hinweis';
			leer.textContent = t('keine_treffer');
			ziel.appendChild(leer);
		}
	}

	function grundLegen() {
		if (!host || !host.buehne) { return; }
		var sprache = window.MQL_SPRACHE || 'de';
		host.buehne.classList.add('epik-grund');
		host.buehne.style.setProperty('--epik-grund',
			"url('/karten/" + sprache + "/268437554.webp')");
	}
	function grundEntfernen() {
		if (!host || !host.buehne) { return; }
		host.buehne.classList.remove('epik-grund');
		host.buehne.style.removeProperty('--epik-grund');
	}

	function montiere(neuerHost) {
		host = neuerHost;
		if (!daten) { return; }
		Object.keys(daten.quests).forEach(function (id) { host.merke(daten.quests[id]); });
		aktualisiereZustand();
		grundLegen();
	}

	function setzeDaten(neueDaten) {
		daten = neueDaten || null;
		offen = {};
		if (daten && daten.quests) {
			Object.keys(daten.quests).forEach(function (id) {
				daten.quests[id].i = daten.quests[id].i || id;
			});
			aktualisiereZustand();
		}
	}

	function kennung(quest) { return quest && quest.i; }

	/** Open the path to a station (or side quest) and scroll to its row. */
	function zeige(quest) {
		if (!daten || !quest) { return false; }
		var row = daten.quests[quest.i];
		if (!row) { return false; }
		var ziel = null;
		if (row.si != null) {
			(daten.gruppen || []).forEach(function (gruppe) {
				(gruppe.buecher || []).forEach(function (buch) {
					if ((buch.stationen || []).indexOf(row.si) >= 0) {
						ziel = { gruppe: gruppe.name, buch: buch.kind === 'arc' ? null : buch.name,
							station: row.si };
					}
				});
			});
		} else {
			(daten.gruppen || []).forEach(function (gruppe) {
				(gruppe.buecher || []).forEach(function (buch) {
					if ((buch.seiten || []).indexOf(row.i) >= 0) {
						ziel = { gruppe: gruppe.name, buch: buch.kind === 'arc' ? null : buch.name,
							seite: row.i };
					}
				});
			});
		}
		if (!ziel) { return false; }
		offen[ziel.gruppe] = true;
		if (ziel.buch) { offen[ziel.gruppe + '|' + ziel.buch] = true; }
		zeichnen();
		var zeile = ziel.station != null
			? host.liste.querySelector('li[data-station="' + ziel.station + '"]')
			: host.liste.querySelector('li[data-id="' + ziel.seite + '"]');
		if (!zeile) { zeile = host.liste.querySelector('li.aktiv'); }
		if (zeile) { try { zeile.scrollIntoView({ block: 'center' }); } catch (fehler) {} }
		return true;
	}

	function name() {
		var sprache = window.MQL_SPRACHE || document.documentElement.lang || 'de';
		return { de: 'Epische Geschichte', en: 'Epic Story', fr: 'Histoire épique' }[sprache]
			|| 'Epic Story';
	}
	function schluessel() { return '|' + name(); }

	function zahlungsWerte() {
		if (!daten) { return { alle: 0 }; }
		aktualisiereZustand();
		var suchSatz = trefferSet();
		var werte = { alle: 0, offen: 0, laufend: 0, erledigt: 0 };
		(daten.stationen || []).forEach(function (station, index) {
			if (!station.counts_progress) { return; }
			if (suchSatz && !(station.members || []).some(function (id) { return suchSatz[id]; })) {
				return;
			}
			werte.alle += 1;
			var z = stationZ[index] || {};
			if (z.erledigt) { werte.erledigt += 1; }
			else if (z.laufend) { werte.laufend += 1; }
			else { werte.offen += 1; }
		});
		return werte;
	}

	window.MQL_EPIK_ANSICHT = {
		setzeDaten: setzeDaten,
		bereit: function () { return !!daten; },
		adresse: function () {
			return window.location.pathname + '?gebiet=' + encodeURIComponent(name()).replace(/%20/g, '+');
		},
		passt: function (knoten) {
			return !!(daten && knoten && knoten.schluessel === schluessel());
		},
		knoten: function () {
			if (!daten) { return null; }
			aktualisiereZustand();
			var rows = [];
			(daten.stationen || []).forEach(function (station, index) {
				if (!station.counts_progress) { return; }
				var mitglieder = stationRows(station);
				var rep = modul().waehleZeile(mitglieder) || mitglieder[0];
				if (rep) { rows.push(rep); }
			});
			return { schluessel: schluessel(), name: name(), tiefe: 1,
				quests: rows, eigene: [], kinder: {}, reihenfolge: [], karte: daten.karte,
				eigeneZaehlung: true };
		},
		karte: function () { return daten ? daten.karte : null; },
		ansicht: function () { return null; },
		brauchtDaten: function () {
			if (daten) { return false; }
			var gewaehlt = '';
			try { gewaehlt = (new URLSearchParams(window.location.search).get('gebiet') || '').toLowerCase(); }
			catch (fehler) { gewaehlt = ''; }
			return gewaehlt === name().toLowerCase();
		},
		laden: function (fertig, fehler) {
			if (daten) { fertig(); return; }
			var sprache = window.MQL_SPRACHE || 'de';
			var skript = document.createElement('script');
			skript.src = 'epik-' + sprache + '.js?v=' + (window.MQL_STAND || '0');
			skript.onload = function () {
				setzeDaten(window.MQL_EPIK_DATEN || null);
				fertig();
			};
			skript.onerror = function () {
				if (fehler) { fehler(); } else { fertig(); }
			};
			document.head.appendChild(skript);
		},
		montiere: montiere,
		verlasse: grundEntfernen,
		zeichneListe: zeichnen,
		zeige: zeige,
		zahlen: zahlungsWerte
	};
})();
