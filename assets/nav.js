// Shared site bar. The season is the master setting: it lives in the URL of every page and is carried across sections.
// A page sets window.SITE_PAGE = { section: "pace" | "luck" | "goat", year } before loading this file. The GOAT page is all-time, so it has no season.
(function () {
  const YEARS = [2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];
  const LUCK = [2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];
  const me = document.currentScript, root = me.src.replace(/assets\/nav\.js(\?.*)?$/, "");
  const P = window.SITE_PAGE || { section: "pace", year: YEARS[YEARS.length - 1] };
  const href = (sec, y) => sec === "goat" ? root + "goat/" : sec === "pace" ? root + "pace/#" + y : (LUCK.includes(y) ? root + "luck/" + y + "/" : root + "luck/none.html#" + y);
  const box = document.getElementById("sitenav"); if (!box) return;
  box.className = "sitenav";
  box.innerHTML = `<div class="in"><a class="brand" href="${root}"><i></i>F1 stats</a>
    <nav class="seg" aria-label="Section"><a data-sec="pace">Race pace</a><a data-sec="luck">Points &amp; luck</a><a data-sec="goat">GOAT</a></nav>
    <label${P.section === "goat" ? " hidden" : ""}>Season <select aria-label="Season">${[...YEARS].reverse().map(y => `<option value="${y}">${y}</option>`).join("")}</select></label></div>`;
  const sel = box.querySelector("select");
  const paint = y => {
    sel.value = String(y);
    box.querySelectorAll(".seg a").forEach(a => {
      const s = a.dataset.sec; a.href = href(s, y);
      if (s === P.section) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
      a.classList.toggle("off", s === "luck" && !LUCK.includes(y));
      a.title = s === "luck" && !LUCK.includes(y) ? `Points & luck is built for ${LUCK.join(" and ")} so far` : "";
    });
  };
  sel.addEventListener("change", () => {
    const y = +sel.value;
    if (P.section === "pace" && window.onSiteYear) { window.onSiteYear(y); paint(y); return; }
    location.href = href(P.section, y);
  });
  window.siteNavSetYear = y => { P.year = y; paint(y); };
  paint(P.year);
})();
