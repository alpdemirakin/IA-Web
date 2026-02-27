const puppeteer = require('puppeteer');

(async () => {
  const browser = await puppeteer.launch({ headless: 'new', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });

  const pages = [
    { url: 'http://localhost:3000/', name: 'home' },
    { url: 'http://localhost:3000/pages/services.html', name: 'services' },
    { url: 'http://localhost:3000/pages/company.html', name: 'company' },
    { url: 'http://localhost:3000/pages/contact.html', name: 'contact' },
  ];

  for (const p of pages) {
    await page.goto(p.url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => {
      document.querySelectorAll('.reveal').forEach(el => el.classList.add('visible'));
    });
    await new Promise(r => setTimeout(r, 700));
    await page.screenshot({ path: `assets/img/ss-${p.name}.png`, fullPage: true });
    console.log('captured:', p.name);
  }
  await browser.close();
})();
