from django.urls import path

from . import views

app_name = "tienda"

urlpatterns = [
    path("", views.DashboardView.as_view(), name="index"),
    # Categorias
    path("categorias/", views.CategoriaListView.as_view(), name="categoria_list"),
    path("categorias/crear/", views.CategoriaCreateView.as_view(), name="categoria_create"),
    path("categorias/inactivas/", views.CategoriaInactivaListView.as_view(), name="categoria_inactivas"),
    path("categorias/<int:pk>/editar/", views.CategoriaUpdateView.as_view(), name="categoria_update"),
    path("categorias/<int:pk>/eliminar/", views.CategoriaDeleteView.as_view(), name="categoria_delete"),
    path("categorias/<int:pk>/restaurar/", views.CategoriaRestoreView.as_view(), name="categoria_restore"),
    path("categorias/nueva/", views.CategoriaCreateView.as_view()),
    # Peliculas
    path("peliculas/", views.PeliculaListView.as_view(), name="pelicula_list"),
    path("peliculas/<int:pk>/", views.PeliculaDetailView.as_view(), name="pelicula_detail"),
    path("peliculas/crear/", views.PeliculaCreateView.as_view(), name="pelicula_create"),
    path("peliculas/precios/lote/", views.PrecioCategoriaLoteView.as_view(), name="pelicula_precio_lote"),
    path("peliculas/inactivas/", views.PeliculaInactivaListView.as_view(), name="pelicula_inactivas"),
    path("peliculas/<int:pk>/editar/", views.PeliculaUpdateView.as_view(), name="pelicula_update"),
    path("peliculas/<int:pk>/eliminar/", views.PeliculaDeleteView.as_view(), name="pelicula_delete"),
    path("peliculas/<int:pk>/restaurar/", views.PeliculaRestoreView.as_view(), name="pelicula_restore"),
    path("peliculas/nueva/", views.PeliculaCreateView.as_view()),
    # Clientes
    path("clientes/", views.ClienteListView.as_view(), name="cliente_list"),
    path("clientes/<int:pk>/", views.ClienteDetailView.as_view(), name="cliente_detail"),
    path("clientes/crear/", views.ClienteCreateView.as_view(), name="cliente_create"),
    path("clientes/importar-csv/", views.ClienteImportCsvView.as_view(), name="cliente_import_csv"),
    path("clientes/inactivos/", views.ClienteInactivoListView.as_view(), name="cliente_inactivos"),
    path("clientes/<int:pk>/editar/", views.ClienteUpdateView.as_view(), name="cliente_update"),
    path("clientes/<int:pk>/eliminar/", views.ClienteDeleteView.as_view(), name="cliente_delete"),
    path("clientes/<int:pk>/restaurar/", views.ClienteRestoreView.as_view(), name="cliente_restore"),
    path("clientes/sin-alquileres/", views.ClientesSinAlquileresListView.as_view(), name="clientes_sin_alquileres"),
    path("clientes/nuevo/", views.ClienteCreateView.as_view()),
    # Alquileres
    path("alquileres/", views.AlquilerListView.as_view(), name="alquiler_list"),
    path("alquileres/exportar/", views.AlquilerExportCsvView.as_view(), name="alquiler_export_csv"),
    path("alquileres/crear/", views.AlquilerCreateView.as_view(), name="alquiler_create"),
    path("alquileres/cobro-masivo/", views.CobroMasivoView.as_view(), name="alquiler_cobro_masivo"),
    path(
        "alquileres/<int:pk>/pagar/",
        views.MarcarPagadoView.as_view(),
        name="alquiler_marcar_pagado",
    ),
    path("alquileres/busqueda/", views.AlquilerSearchListView.as_view(), name="alquiler_search"),
    path("alquileres/exportar-csv/", views.AlquilerExportCsvView.as_view()),
    path("alquileres/nuevo/", views.AlquilerCreateView.as_view()),
    path("alquileres/<int:pk>/marcar-pagado/", views.MarcarPagadoView.as_view()),
    path("alquileres/buscar/", views.AlquilerSearchListView.as_view()),
    # Ventas (en esta versión: alquileres pagados)
    path("ventas/", views.VentasListView.as_view(), name="ventas_list"),
    path("ventas/simulacion/", views.SimularVentasView.as_view(), name="ventas_simular"),
    path("ventas/cerrar-caja/", views.CerrarCajaDiariaView.as_view(), name="ventas_cerrar_caja"),
    path("ventas/ticket-promedio/", views.TicketPromedioView.as_view(), name="ticket_promedio"),
    path("ventas/simular/", views.SimularVentasView.as_view()),
    path("auditoria/", views.AuditoriaRecienteListView.as_view(), name="auditoria_list"),
    path("alquileres/vencidos/", views.AlquileresVencidosListView.as_view(), name="alquileres_vencidos"),
    # Auth
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("cambiar-password-inicial/", views.PasswordChangeInitialView.as_view(), name="password_change_initial"),
]

