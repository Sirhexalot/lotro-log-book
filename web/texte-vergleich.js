/* Texts of the item comparison on item pages, in three languages.
 * Merged into window.MQL_TEXTE; the page reads them without MQL_T, because a
 * catalogue page without relation lists loads no text loader at all.
 */
(function () {
	'use strict';

	var zusatz = {
		de: {
			vgl_titel: 'Vergleich mit deinem getragenen Stück',
			vgl_getragen: 'Du trägst',
			vgl_stufe: 'Stufe',
			vgl_wert: 'Wert',
			vgl_dein: 'Dein Stück',
			vgl_dieser: 'Dieser Gegenstand',
			vgl_unterschied: 'Unterschied',
			vgl_besser: 'In allen Werten besser',
			vgl_schlechter: 'In allen Werten schlechter',
			vgl_tausch: 'Andere Werte im Tausch',
			vgl_gleich: 'Keine Unterschiede',
			vgl_leer: 'Auf diesem Platz trägst du nichts.',
			vgl_ohne_werte: 'Der Spielstand nennt für dein getragenes Stück keine Werte; verglichen ist nur die Gegenstandsstufe.',
			vgl_quelle: 'Werte aus deinem Spielstand und dem Gegenstandskatalog.',
			vgl_basis: 'Werte auf Gegenstandsstufe {stufe}.',
			vgl_skaliert: 'Dieses Stück skaliert mit deiner Stufe. Die Werte oben gelten auf Höchststufe; die Kurve für deine Stufe fehlt.',
			vgl_auswahl: 'Getragenes Stück wählen'
		},
		en: {
			vgl_titel: 'Compared with what you wear',
			vgl_getragen: 'You wear',
			vgl_stufe: 'Level',
			vgl_wert: 'Stat',
			vgl_dein: 'Yours',
			vgl_dieser: 'This item',
			vgl_unterschied: 'Difference',
			vgl_besser: 'Better in every stat',
			vgl_schlechter: 'Worse in every stat',
			vgl_tausch: 'Other stats in exchange',
			vgl_gleich: 'No differences',
			vgl_leer: 'Nothing is worn in this slot.',
			vgl_ohne_werte: 'Your save names no values for the item you wear; only the item level is compared.',
			vgl_quelle: 'Values from your save and the item catalogue.',
			vgl_basis: 'Values at item level {stufe}.',
			vgl_skaliert: 'This item scales with your level. The values above are at its maximum level; the curve for your level is missing.',
			vgl_auswahl: 'Choose the worn item'
		},
		fr: {
			vgl_titel: 'Comparaison avec la pièce que vous portez',
			vgl_getragen: 'Vous portez',
			vgl_stufe: 'Niveau',
			vgl_wert: 'Valeur',
			vgl_dein: 'Votre pièce',
			vgl_dieser: 'Cet objet',
			vgl_unterschied: 'Différence',
			vgl_besser: 'Meilleur sur toutes les valeurs',
			vgl_schlechter: 'Moins bon sur toutes les valeurs',
			vgl_tausch: 'D’autres valeurs en échange',
			vgl_gleich: 'Aucune différence',
			vgl_leer: 'Rien n’est porté à cet emplacement.',
			vgl_ohne_werte: 'Votre sauvegarde ne donne aucune valeur pour la pièce portée ; seul le niveau d’objet est comparé.',
			vgl_quelle: 'Valeurs de votre sauvegarde et du catalogue d’objets.',
			vgl_basis: 'Valeurs au niveau d’objet {stufe}.',
			vgl_skaliert: 'Cet objet évolue avec votre niveau. Les valeurs ci-dessus sont au niveau maximal ; la courbe de votre niveau manque.',
			vgl_auswahl: 'Choisir la pièce portée'
		}
	};

	window.MQL_TEXTE = window.MQL_TEXTE || {};
	Object.keys(zusatz).forEach(function (sprache) {
		var vorhanden = window.MQL_TEXTE[sprache] || (window.MQL_TEXTE[sprache] = {});
		Object.keys(zusatz[sprache]).forEach(function (schluessel) {
			vorhanden[schluessel] = zusatz[sprache][schluessel];
		});
	});
})();
