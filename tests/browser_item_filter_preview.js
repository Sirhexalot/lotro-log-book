/* Real-index visual/layout regression. Run tools/filter_vorschau.py first. */
'use strict';
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const base=process.env.LLB_ITEM_PREVIEW || 'http://127.0.0.1:8924';
(async()=>{
	const browser=await chromium.launch();
	try {
		for(const lang of ['de','en','fr']) {
			const context=await browser.newContext(), page=await context.newPage();
			const errors=[];page.on('pageerror',e=>errors.push(String(e)));
			await page.goto(base+'/gegenstaende.html?lang='+lang,{waitUntil:'domcontentloaded'});
			await page.waitForFunction(()=>window.MQL_ITEM_FILTER&&!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
			for(const width of [390,768,901,1280,1440]) {
				await page.setViewportSize({width,height:900});
				assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
				assert.equal(await page.locator('.filter-result-toolbar select').isHidden(),true);
			}
			// Each category occurs exactly once; no duplicate checkbox + expansion caption.
			assert.equal(await page.locator('.filter-panel').evaluate(n=>{
				const cat=n.querySelector('details');
				return Array.from(cat.querySelectorAll(':scope > details > summary')).every(s=>s.querySelectorAll('label').length===1);
			}),true);
			assert.equal(await page.locator('#gs-ergebnis .gs-name').count(),50);
			assert.equal(await page.locator('#gs-ergebnis .gs-meta').count(),50);
			assert.equal(await page.locator('#gs-ergebnis tbody tr').count(),50);
			// Every row carries the 64 px icon tile; a missing id falls back to the symbol.
			assert.equal(await page.locator('#gs-ergebnis .mql-row-icon').count(),50);
			if(lang==='de') {
				const longName=page.locator('.filter-option>span').filter({hasText:/^Legendärer Gegenstand$/});
				assert.equal(await longName.evaluate(n=>n.getBoundingClientRect().height<=parseFloat(getComputedStyle(n).lineHeight)+1),true);
			}
			assert.equal(await page.locator('.filter-group-heading').first().evaluate(n=>getComputedStyle(n).backgroundColor==='rgba(0, 0, 0, 0)'&&getComputedStyle(n.parentElement).borderTopStyle==='solid'),true);
			// Content geometry, not merely presence/overflow: same axes across groups.
			assert.deepEqual(await page.evaluate(()=>{
				const failures=[], rect=n=>n.getBoundingClientRect(), near=(a,b)=>Math.abs(a-b)<=1;
				const visible=n=>n.checkVisibility();
				const rows=Array.from(document.querySelectorAll('.filter-option')).filter(n=>visible(n)&&n.style.getPropertyValue('--depth')==='0');
				const reference=rows[0];
				for(const row of rows){
					for(const selector of ['input','span','small']){
						const a=rect(row.querySelector(selector)),b=rect(reference.querySelector(selector));
						if(!near(selector==='small'?a.right:a.left,selector==='small'?b.right:b.left)){failures.push('column '+selector);}
					}
					const input=rect(row.querySelector('input')),text=rect(row.querySelector('span'));
					if(!near(input.y+input.height/2,text.y+text.height/2)){failures.push('checkbox center');}
					const summary=row.closest('summary');
					if(summary){const arrow=rect(summary.querySelector('svg'));if(!near(arrow.y+arrow.height/2,input.y+input.height/2)){failures.push('arrow center');}}
				}
				const first=document.querySelector('#gs-ergebnis tbody tr'), title=rect(first.querySelector('.gs-name')),meta=rect(first.querySelector('.gs-meta'));
				const list=rect(document.querySelector('.filter-results-home')),header=rect(document.querySelector('.filter-result-header'));
				if(!near(title.left,meta.left)){failures.push('result text');}
				const gap=parseFloat(getComputedStyle(document.querySelector('.filter-grid')).rowGap)||0;
				if(!near(list.top-header.bottom,gap)){failures.push('result gap');}
				if(!near(rect(document.querySelector('.filter-result-toolbar')).left,list.left)){failures.push('count edge');}
				// Deliberately wrap a label: controls stay on its first text line.
				const span=reference.querySelector('span'),original=span.textContent;
				span.textContent='Ein sehr langer mehrzeiliger Filtername für die Ausrichtungsprüfung';
				window.dispatchEvent(new Event('resize'));
				const c=rect(reference.querySelector('input')),range=document.createRange();
				range.selectNodeContents(span);
				const firstLine=range.getClientRects()[0];
				if(!reference.classList.contains('filter-option-wrapped')||!near(c.y+c.height/2,firstLine.y+firstLine.height/2)){failures.push('multiline first-line alignment');}
				span.textContent=original;window.dispatchEvent(new Event('resize'));
				return failures;
			}),[]);
			// Facet optimization must preserve the independent category counts.
			assert.equal(await page.evaluate(()=>{
				const rows=MQL_GEGENSTAENDE.e;
				const labels=Array.from(document.querySelectorAll('.filter-panel>div>details:first-child input[type=checkbox]'));
				return MQL_GEGENSTAENDE.kat.every((name,i)=>{
					const input=labels.find(n=>n.dataset.filterKey==='tree:'+JSON.stringify({kat:MQL_GEGENSTAENDE.katKey[i]}));
					return input && input.closest('label').querySelector('small').textContent===rows.filter(r=>r[3]===i).length.toLocaleString(document.documentElement.lang);
				});
			}),true);
			// Stats are a separate filter group; selecting several is AND-linked
			// and shows the selected values in each matching result row.
			const stats = page.locator('details[data-key="stats"]');
			assert.equal(await stats.count(),1);
			await stats.locator('summary.filter-group-heading').click();
			/* The remaining values are their own group but share the filter. */
			const statsMehr = page.locator('details[data-key="stats-mehr"]');
			assert.equal(await statsMehr.count(),1,'More stats group missing');
			if (!(await statsMehr.evaluate(n => n.open))) {
				await statsMehr.locator('summary.filter-group-heading').click();
			}
			for (const key of ['AGILITY','VITALITY']) {
				await stats.locator('input[data-filter-key="stats:\\"'+key+'\\""]').check();
			}
			await page.waitForFunction(()=>!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
			assert.deepEqual(await page.evaluate(()=>MQL_ITEM_FILTER.getState().filters.stats),['AGILITY','VITALITY']);
			assert.match(new URL(page.url()).searchParams.get('werte')||'',/AGILITY/);
			assert.match(new URL(page.url()).searchParams.get('werte')||'',/VITALITY/);
			assert.equal(await page.locator('#gs-ergebnis .gs-werte').count(),50);
			assert.equal(await page.locator('#gs-ergebnis .gs-werte').first().evaluate(n=>{
				const wanted=['AGILITY','VITALITY'].map(k=>MQL_WERTARTEN.namen[k]);
				return wanted.every(name=>n.textContent.includes(name));
			}),true);
			/* Both groups share one filter: same edge, one state, one address key. */
			const kante = await page.locator('input[data-filter-key=\'stats:"AGILITY"\']').boundingBox();
			const weitere = await statsMehr.locator('input').first().boundingBox();
			assert.ok(Math.abs(weitere.x - kante.x) < 1,
				'Weitere Werte rückt ein: ' + weitere.x + ' statt ' + kante.x);
			if(lang==='de') {
				await page.goto(base+'/gegenstaende.html?lang=de&q=Feueröl&class=Hunter%2CWarden',{waitUntil:'domcontentloaded'});
				await page.waitForFunction(()=>window.MQL_ITEM_FILTER&&!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
				assert.deepEqual(await page.evaluate(()=>MQL_ITEM_FILTER.getState().filters.playerClass),['Hunter','Warden']);
				assert.ok(await page.locator('#gs-ergebnis a[href*="/7000108E/"]').count()>0,
					'item required by both selected player classes should match');
				await page.goto(base+'/gegenstaende.html?lang=de&monster=Blackarrow',{waitUntil:'domcontentloaded'});
				await page.waitForFunction(()=>window.MQL_ITEM_FILTER&&!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
				assert.deepEqual(await page.evaluate(()=>MQL_ITEM_FILTER.getState().filters.monsterPlay),['Blackarrow']);
				assert.ok(await page.evaluate(()=>Array.from(document.querySelectorAll('#gs-ergebnis a[href]')).every(a=>{
					const id=a.getAttribute('href').split('/').filter(Boolean).pop();
					const row=MQL_GEGENSTAENDE.e.find(item=>item[0]===id);
					return row&&String(row[10]||'').split(';').includes('Blackarrow');
				})),'Monster-Play filter leaked other classes');
				await page.goto(base+'/gegenstaende.html?lang=de&mvon=130&mbis=130&qual=2',{waitUntil:'domcontentloaded'});
				await page.waitForFunction(()=>window.MQL_ITEM_FILTER&&!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
				assert.ok(await page.locator('#gs-ergebnis a[href*="/7005FE09/"]').count()>0,
					'minimum level range should match independently of item level');
				await page.goto(base+'/gegenstaende.html?lang=de&mvon=456&mbis=456',{waitUntil:'domcontentloaded'});
				await page.waitForFunction(()=>window.MQL_ITEM_FILTER&&!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
				assert.equal(await page.locator('#gs-ergebnis a[href*="/7005FE09/"]').count(),0,
					'minimum-level range must not use item level');
				await page.goto(base+'/gegenstaende.html?lang=de&class=Hunter&monster=Blackarrow',{waitUntil:'domcontentloaded'});
				await page.waitForFunction(()=>window.MQL_ITEM_FILTER&&!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
				assert.ok(await page.evaluate(()=>MQL_ITEM_FILTER.getState().filters.playerClass.includes('Hunter')&&MQL_ITEM_FILTER.getState().filters.monsterPlay.includes('Blackarrow')),
					'both class dimensions must compose');
				await page.evaluate(()=>MQL_ITEM_FILTER.dispatch({type:'reset'}));
				await page.waitForFunction(()=>!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
				assert.deepEqual(await page.evaluate(()=>MQL_ITEM_FILTER.getState().filters.playerClass),[]);
				assert.deepEqual(await page.evaluate(()=>MQL_ITEM_FILTER.getState().filters.monsterPlay),[]);
				assert.equal(await page.evaluate(()=>MQL_ITEM_FILTER.getState().filters.minLevel.min),null);
				// Catalogue stats are already in game units (unlike imported
				// character values). The level-50 bow has 14 Agility, not 0.
				await page.goto(base+'/gegenstaende.html?lang=de&q=Fortgeschrittener+Bogen&werte=AGILITY',{waitUntil:'domcontentloaded'});
				await page.waitForFunction(()=>window.MQL_ITEM_FILTER&&!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
				const bow=page.locator('#gs-ergebnis a[href*="/7003A431/"] .gs-werte');
				assert.equal(await bow.count(),1);
				assert.equal(await bow.evaluate(n=>
					n.textContent.includes(MQL_WERTARTEN.namen.AGILITY+' 14')
				),true,'catalogue Agility should display 14');
			}
			await page.evaluate(()=>MQL_ITEM_FILTER.dispatch({type:'reset'}));
			await page.waitForFunction(()=>!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
			await page.setViewportSize({width:390,height:844});await page.locator('.filter-open').click();
			await page.locator('dialog input[type=checkbox]').first().check();
			await page.waitForFunction(()=>!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
			assert.equal((await page.evaluate(()=>MQL_ITEM_FILTER.getState())).filters.tree.length,1);
			await page.keyboard.press('Escape');await page.waitForFunction(()=>!document.querySelector('dialog').open);
			assert.deepEqual(errors,[]);await context.close();
			console.log(lang+': real item index, layout, unique categories, result metadata and mobile selection passed');
		}
	} finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
