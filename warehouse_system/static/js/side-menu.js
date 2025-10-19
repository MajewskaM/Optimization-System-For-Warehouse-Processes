const sideMenu = document.getElementById("mySideMenu");
const overlay = document.getElementById("menu-overlay");

function openNav() {
    sideMenu.style.left = "0";
    overlay.style.display = "block";
}

function closeNav() {
    sideMenu.style.left = "-250px";
    overlay.style.display = "none";
}