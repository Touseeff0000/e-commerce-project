// Main JavaScript for Cloth Shop

document.addEventListener('DOMContentLoaded', function() {
    // Navbar scroll effect
    const navbar = document.getElementById('mainNavbar');
    
    window.addEventListener('scroll', function() {
        if (window.scrollY > 50) {
            navbar.style.backgroundColor = 'rgba(26, 26, 26, 0.98)';
            navbar.style.boxShadow = '0 15px 40px rgba(0,0,0,0.3)';
        } else {
            navbar.style.backgroundColor = 'rgba(26, 26, 26, 0.9)';
            navbar.style.boxShadow = '0 10px 30px rgba(0,0,0,0.15)';
        }
    });
});
