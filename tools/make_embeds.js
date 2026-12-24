// Preview pictures for Discord link embeds: header + title of every card on the built page.
// Run after build_source.py when a card's look changes, then build again:
//   node tools/make_embeds.js            -> tools/media/embed/<mod id>.jpg
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

// Moment of the title animation / header video that looks best as a still (ms / s).
const TITLE_MS = { kunigami: 4000, joker: 600 };
const VIDEO_S = { joker: 0.3, flowery: 0.3 };

(async () => {
  const out = path.join(__dirname, 'media', 'embed');
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 900, height: 1100 }, deviceScaleFactor: 1.5 });
  await page.goto('file://' + path.join(__dirname, '..', 'docs', 'index.html'));
  // Fixed header height (wide picture), and no version label so the picture stays valid across updates.
  await page.addStyleTag({ content: `
    .card.special .hero-media { height: 300px !important; max-height: none !important; aspect-ratio: auto !important; }
    .card.special .hero-media video, .card.special .hero-media img { height: 100% !important; max-height: none !important; object-fit: cover !important; }
    .card.special > img { height: 300px !important; max-height: none !important; }
    #kunigami .hero-media video { object-position: center top !important; }
    .ver { visibility: hidden !important; }` });
  for (const id of await page.$$eval('.card.special', c => c.map(x => x.id))) {
    const box = await page.evaluate(async ([id, t, at]) => {
      const card = document.getElementById(id);
      document.getAnimations().forEach(a => { a.pause(); a.currentTime = t; });
      card.querySelectorAll('svg').forEach(s => { s.pauseAnimations(); s.setCurrentTime(t / 1000); });
      const v = card.querySelector('video');
      if (v) {
        v.removeAttribute('autoplay'); v.pause();
        await new Promise(r => { v.onseeked = r; v.currentTime = at ?? v.duration - 0.05; setTimeout(r, 3000); });
      }
      const a = card.getBoundingClientRect(), p = card.querySelector('.body p').getBoundingClientRect();
      return { x: a.left + scrollX, y: a.top + scrollY, width: a.width, height: p.top - a.top - 4 };
    }, [id, TITLE_MS[id] ?? 1500, VIDEO_S[id]]);
    await page.screenshot({ path: path.join(out, id + '.jpg'), type: 'jpeg', quality: 88, fullPage: true, clip: box });
    console.log(id, Math.round(box.width * 1.5) + 'x' + Math.round(box.height * 1.5));
  }
  await browser.close();
})();
