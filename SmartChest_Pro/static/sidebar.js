// sidebar.js - Versión Corregida
function cargarSidebar() {
    const sidebarHTML = `
    <aside class="w-64 bg-white border-r border-slate-200 flex flex-col justify-between p-4 h-screen sticky top-0">
        <div>
            <div class="flex items-center gap-2 px-2 mb-10">
                <svg class="w-8 h-8 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="2.5"><path d="M22 12h-4l-3 9L9 3l-3 9H2"></path></svg>
                <h1 class="text-2xl font-bold text-slate-800 tracking-tight">SmartChest</h1>
            </div>
            
            <nav class="space-y-2">
                <a href="/dashboard" id="nav-inicio" class="nav-link flex items-center gap-3 px-4 py-3 text-slate-500 hover:bg-slate-50 rounded-xl transition">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"></path></svg>
                    Inicio
                </a>
                <a href="/nuevo-analisis" id="nav-nuevo" class="nav-link flex items-center gap-3 px-4 py-3 text-slate-500 hover:bg-slate-50 rounded-xl transition">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path d="M12 4v16m8-8H4" stroke-width="2"></path></svg>
                    Nuevo Análisis
                </a>
                <a href="/historial" id="nav-historial" class="nav-link flex items-center gap-3 px-4 py-3 text-slate-500 hover:bg-slate-50 rounded-xl transition">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path></svg>
                    Historial
                </a>
            </nav>
        </div>

        <button class="flex items-center gap-3 px-4 py-3 text-slate-400 hover:text-red-500 transition border-t border-slate-100 pt-6">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"></path></svg>
            Cerrar Sesión
        </button>
    </aside>
    `;

    const contenedor = document.getElementById('sidebar-container');
    if (contenedor) {
        contenedor.innerHTML = sidebarHTML;
        marcarActivo();
    }
}

function marcarActivo() {
    const path = window.location.pathname;
    const links = document.querySelectorAll('.nav-link');
    
    links.forEach(link => {
        const href = link.getAttribute('href');
        // Verificamos si la URL actual coincide con el href
        if (path === href || (path === '/' && href === '/dashboard')) {
            link.classList.remove('text-slate-500', 'hover:bg-slate-50');
            link.classList.add('bg-[#1e40af]', 'text-white', 'shadow-lg', 'shadow-blue-100', 'font-semibold');
        }
    });
}

// Ejecutar inmediatamente y también al cargar el DOM
cargarSidebar(); 
document.addEventListener('DOMContentLoaded', cargarSidebar);