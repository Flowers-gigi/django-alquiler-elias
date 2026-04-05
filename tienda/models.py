from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class Categoria(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    descripcion = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre


class Cliente(models.Model):
    nombre = models.CharField(max_length=120)
    dni = models.CharField(
        max_length=8,
        unique=True,
        validators=[RegexValidator(r"^\d{8}$", "El DNI debe tener exactamente 8 dígitos.")],
    )
    email = models.EmailField(blank=True, null=True, unique=True)
    telefono = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    @staticmethod
    def _next_generated_dni() -> str:
        usados = set(Cliente.objects.exclude(dni="").values_list("dni", flat=True))
        numero = 1
        while True:
            candidato = f"{numero:08d}"
            if candidato not in usados:
                return candidato
            numero += 1

    def __str__(self) -> str:
        return self.nombre

    def save(self, *args, **kwargs):
        if not self.dni:
            self.dni = self._next_generated_dni()
        self.full_clean()
        super().save(*args, **kwargs)


class Pelicula(models.Model):
    titulo = models.CharField(max_length=200)
    anio = models.PositiveIntegerField(validators=[MinValueValidator(1900)], verbose_name="Año")
    duracion_minutos = models.PositiveIntegerField(default=90, validators=[MinValueValidator(1)], verbose_name="Duración en minutos")
    director = models.CharField(max_length=120, blank=True)
    pais_origen = models.CharField(max_length=80, blank=True, verbose_name="País de origen")
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="peliculas")
    precio_alquiler = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    stock = models.PositiveIntegerField(default=2, validators=[MinValueValidator(0)], verbose_name="Stock disponible")
    slug = models.SlugField(max_length=255, unique=True, blank=True, null=True, help_text="Debe empezar con elias--17")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["titulo", "anio"]
        unique_together = [("titulo", "anio")]

    def clean(self):
        super().clean()
        prefijo = "elias--17"
        if self.slug and not self.slug.startswith(prefijo):
            raise ValidationError({"slug": f"El slug debe empezar con '{prefijo}'."})

    def save(self, *args, **kwargs):
        precio_anterior = None
        if self.pk:
            precio_anterior = (
                Pelicula.objects.filter(pk=self.pk)
                .values_list("precio_alquiler", flat=True)
                .first()
            )
        if not self.slug:
            base_slug = slugify(f"{self.titulo}-{self.anio}")
            self.slug = f"elias--17-{base_slug}"
        self.full_clean()
        super().save(*args, **kwargs)

        if precio_anterior is not None and precio_anterior != self.precio_alquiler:
            HistorialPrecioPelicula.objects.create(
                pelicula=self,
                precio_anterior=precio_anterior,
                precio_nuevo=self.precio_alquiler,
            )

    def __str__(self) -> str:
        return f"{self.titulo} ({self.anio})"


class MetodoPago(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    descripcion = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "Método de pago"
        verbose_name_plural = "Métodos de pago"

    def __str__(self) -> str:
        return self.nombre


class Alquiler(models.Model):
    ESTADO_PENDIENTE = "pendiente"
    ESTADO_PAGADO = "pagado"
    ESTADO_ANULADO = "anulado"
    ESTADO_CHOICES = [
        (ESTADO_PENDIENTE, "Pendiente"),
        (ESTADO_PAGADO, "Pagado"),
        (ESTADO_ANULADO, "Anulado"),
    ]

    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="alquileres")
    pelicula = models.ForeignKey(Pelicula, on_delete=models.PROTECT, related_name="alquileres")
    metodo_pago = models.ForeignKey(
        MetodoPago,
        on_delete=models.PROTECT,
        related_name="alquileres",
        blank=True,
        null=True,
    )

    # Usamos default para que la simulación pueda fijar fechas explícitas.
    fecha_alquiler = models.DateField(default=timezone.localdate)
    fecha_devolucion = models.DateField(blank=True, null=True)
    fecha_pago = models.DateField(blank=True, null=True)
    estado = models.CharField(max_length=10, choices=ESTADO_CHOICES, default=ESTADO_PENDIENTE)
    pagado = models.BooleanField(default=False)
    anulado = models.BooleanField(default=False)

    # Guardamos el precio en el momento del alquiler para que no cambie si cambia la película.
    precio = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)

    class Meta:
        ordering = ["-fecha_alquiler", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cliente", "pelicula", "fecha_alquiler"],
                name="unique_alquiler_cliente_pelicula_fecha",
            ),
        ]
        permissions = [
            ("puede_marcar_pagado", "Puede marcar alquiler como pagado"),
            ("puede_simular_ventas", "Puede simular ventas"),
        ]

    def __str__(self) -> str:
        return f"Alquiler: {self.pelicula} - {self.cliente}"

    def clean(self):
        super().clean()

        errors = {}

        if self.fecha_devolucion and self.fecha_alquiler and self.fecha_devolucion < self.fecha_alquiler:
            errors["fecha_devolucion"] = "La fecha de devolución no puede ser anterior a la fecha de alquiler."

        if self.pelicula_id and self.pelicula.stock <= 0:
            errors["pelicula"] = "No hay stock disponible para esta película."

        if self.estado == self.ESTADO_PAGADO and not self.pagado:
            errors["estado"] = "El estado pagado debe reflejarse también en el flag pagado."
        if self.estado == self.ESTADO_ANULADO and not self.anulado:
            errors["estado"] = "El estado anulado debe reflejarse también en el flag anulado."

        if errors:
            raise ValidationError(errors)

    def marcar_pagado(self, fecha_devolucion=None) -> bool:
        """
        Marca el alquiler como pagado y (opcionalmente) registra la devolución.
        """
        if self.pagado or self.anulado:
            return False

        if fecha_devolucion is None:
            fecha_devolucion = timezone.localdate()

        self.pagado = True
        self.estado = self.ESTADO_PAGADO
        self.fecha_devolucion = fecha_devolucion
        self.fecha_pago = timezone.localdate()
        self.save(update_fields=["pagado", "estado", "fecha_devolucion", "fecha_pago"])
        return True

    def anular(self) -> bool:
        """
        Anula el alquiler y devuelve una unidad de stock a la película.
        """
        if self.anulado:
            return False

        self.anulado = True
        self.estado = self.ESTADO_ANULADO
        self.save(update_fields=["anulado", "estado"])

        self.pelicula.stock += 1
        self.pelicula.save(update_fields=["stock"])
        return True

    def save(self, *args, **kwargs):
        if self.precio is None:
            self.precio = self.pelicula.precio_alquiler
        if self.anulado:
            self.estado = self.ESTADO_ANULADO
        elif self.pagado:
            self.estado = self.ESTADO_PAGADO
        else:
            self.estado = self.ESTADO_PENDIENTE
        if self.pagado and self.fecha_pago is None:
            self.fecha_pago = timezone.localdate()
        self.full_clean()
        super().save(*args, **kwargs)


class EventoDominio(models.Model):
    tipo_evento = models.CharField(max_length=100)
    entidad = models.CharField(max_length=100)
    entidad_id = models.PositiveIntegerField(blank=True, null=True)
    descripcion = models.TextField(blank=True)
    payload = models.JSONField(default=dict, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en", "-id"]
        verbose_name = "Evento de dominio"
        verbose_name_plural = "Eventos de dominio"

    def __str__(self) -> str:
        referencia = f"{self.entidad}#{self.entidad_id}" if self.entidad_id else self.entidad
        return f"{self.tipo_evento} - {referencia}"


class HistorialPrecioPelicula(models.Model):
    pelicula = models.ForeignKey(Pelicula, on_delete=models.CASCADE, related_name="historial_precios")
    precio_anterior = models.DecimalField(max_digits=8, decimal_places=2)
    precio_nuevo = models.DecimalField(max_digits=8, decimal_places=2)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en", "-id"]
        verbose_name = "Historial de precio de película"
        verbose_name_plural = "Historiales de precios de películas"

    def __str__(self) -> str:
        return f"{self.pelicula.titulo}: {self.precio_anterior} -> {self.precio_nuevo}"


class PerfilUsuario(models.Model):
    usuario = models.OneToOneField(User, on_delete=models.CASCADE, related_name="perfil_seguridad")
    debe_cambiar_password = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en", "-id"]
        verbose_name = "Perfil de seguridad"
        verbose_name_plural = "Perfiles de seguridad"

    def __str__(self) -> str:
        estado = "pendiente" if self.debe_cambiar_password else "completo"
        return f"{self.usuario.username} - cambio inicial {estado}"


class IntentoLoginFallido(models.Model):
    username_intentado = models.CharField(max_length=150, blank=True)
    direccion_ip = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en", "-id"]
        verbose_name = "Intento de login fallido"
        verbose_name_plural = "Intentos de login fallidos"

    def __str__(self) -> str:
        username = self.username_intentado or "sin-username"
        return f"{username} - {self.creado_en:%Y-%m-%d %H:%M:%S}"


class CierreCajaDiaria(models.Model):
    fecha = models.DateField(unique=True)
    cerrado_por = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cierres_caja",
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name = "Cierre de caja diaria"
        verbose_name_plural = "Cierres de caja diarios"

    def __str__(self) -> str:
        return f"Caja cerrada - {self.fecha}"

    @classmethod
    def esta_cerrada(cls, fecha=None) -> bool:
        fecha = fecha or date.today()
        return cls.objects.filter(fecha=fecha).exists()
