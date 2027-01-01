(function () {
  var data = JSON.parse(document.getElementById("iran-cities").textContent);
  var province = document.getElementById("id_province");
  var city = document.getElementById("id_city");
  province.addEventListener("change", function () {
    var cities = data[province.value] || [];
    city.length = 0;
    city.add(new Option(cities.length ? "انتخاب شهر" : "ابتدا استان را انتخاب کنید", ""));
    cities.forEach(function (name) { city.add(new Option(name, name)); });
  });
})();
