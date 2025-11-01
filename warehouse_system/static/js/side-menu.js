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

document.addEventListener("DOMContentLoaded", () => {
    const currentPath = window.location.pathname;
    document.querySelectorAll(".side-menu a").forEach(link => {
        if (link.pathname === currentPath) {
            link.classList.add("active");
        }
    });
});