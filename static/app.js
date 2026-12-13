// Pencarian dan saringan media di sisi peramban. Situs tetap berfungsi tanpa JavaScript.
(function () {
  var sumberAktif = "";
  var kataAktif = "";

  function terapkan() {
    document.querySelectorAll(".berita").forEach(function (el) {
      var cocokSumber = !sumberAktif || el.dataset.sumber === sumberAktif;
      var cocokKata = !kataAktif || el.dataset.cari.indexOf(kataAktif) !== -1;
      el.hidden = !(cocokSumber && cocokKata);
    });
    document.querySelectorAll(".hari").forEach(function (sec) {
      sec.hidden = !sec.querySelector(".berita:not([hidden])");
    });
  }

  document.querySelectorAll(".cari").forEach(function (input) {
    input.addEventListener("input", function () {
      var q = input.value.trim().toLowerCase();
      if (input.dataset.target !== ".berita") {
        document.querySelectorAll(input.dataset.target).forEach(function (el) {
          el.hidden = q && el.dataset.cari.indexOf(q) === -1;
        });
      } else {
        kataAktif = q;
        terapkan();
      }
    });
  });

  document.querySelectorAll(".filter button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      sumberAktif = btn.dataset.sumber;
      btn.parentNode.querySelectorAll("button").forEach(function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      terapkan();
    });
  });

  // Waktu relatif ("2 jam lalu") untuk berita < 24 jam; tanggal lengkap tetap di tooltip.
  var kini = Date.now();
  document.querySelectorAll("time[datetime]").forEach(function (el) {
    var t = Date.parse(el.getAttribute("datetime"));
    if (isNaN(t)) return;
    var menit = Math.round((kini - t) / 60000);
    if (menit < 0 || menit >= 1440) return;
    el.title = el.textContent;
    el.textContent = menit < 1 ? "baru saja" : menit < 60 ? menit + " menit lalu" : Math.floor(menit / 60) + " jam lalu";
  });
})();
