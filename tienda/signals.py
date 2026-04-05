from django.contrib.auth.models import Group, Permission, User
from django.db.models.signals import post_delete, post_migrate, post_save
from django.dispatch import receiver

from .models import Alquiler, Categoria, Cliente, EventoDominio, Pelicula, PerfilUsuario


def _payload_for_instance(instance):
    if isinstance(instance, Categoria):
        return {
            "nombre": instance.nombre,
            "descripcion": instance.descripcion,
        }
    if isinstance(instance, Cliente):
        return {
            "nombre": instance.nombre,
            "email": instance.email,
            "telefono": instance.telefono,
        }
    if isinstance(instance, Pelicula):
        return {
            "titulo": instance.titulo,
            "anio": instance.anio,
            "precio_alquiler": str(instance.precio_alquiler),
            "stock": instance.stock,
        }
    if isinstance(instance, Alquiler):
        return {
            "cliente": instance.cliente_id,
            "pelicula": instance.pelicula_id,
            "pagado": instance.pagado,
            "precio": str(instance.precio) if instance.precio is not None else None,
        }
    return {}


@receiver(post_delete, sender=Categoria)
@receiver(post_delete, sender=Cliente)
@receiver(post_delete, sender=Pelicula)
@receiver(post_delete, sender=Alquiler)
def registrar_eliminacion_en_auditoria(sender, instance, **kwargs):
    EventoDominio.objects.create(
        tipo_evento="eliminacion",
        entidad=sender.__name__,
        entidad_id=instance.pk,
        descripcion=f"Se eliminó un registro de tipo {sender.__name__}.",
        payload=_payload_for_instance(instance),
    )


@receiver(post_save, sender=Categoria)
@receiver(post_save, sender=Cliente)
@receiver(post_save, sender=Pelicula)
@receiver(post_save, sender=Alquiler)
def registrar_evento_de_negocio_en_guardado(sender, instance, created, **kwargs):
    tipo_evento = "creacion" if created else "actualizacion"
    EventoDominio.objects.create(
        tipo_evento=tipo_evento,
        entidad=sender.__name__,
        entidad_id=instance.pk,
        descripcion=f"Se registró una {tipo_evento} en {sender.__name__}.",
        payload=_payload_for_instance(instance),
    )


@receiver(post_save, sender=User)
def crear_perfil_de_seguridad_para_usuario(sender, instance, created, **kwargs):
    if created:
        PerfilUsuario.objects.get_or_create(usuario=instance)


@receiver(post_migrate)
def crear_grupos_y_permisos_base(sender, **kwargs):
    if getattr(sender, "name", None) != "tienda":
        return

    permisos_cajero = [
        "view_categoria",
        "view_cliente",
        "add_cliente",
        "change_cliente",
        "view_pelicula",
        "view_alquiler",
        "add_alquiler",
        "change_alquiler",
        "puede_marcar_pagado",
    ]
    permisos_supervisor = permisos_cajero + [
        "add_categoria",
        "change_categoria",
        "delete_categoria",
        "add_pelicula",
        "change_pelicula",
        "delete_pelicula",
        "delete_cliente",
        "delete_alquiler",
        "puede_simular_ventas",
    ]

    for nombre_grupo, permisos in {
        "cajero": permisos_cajero,
        "supervisor": permisos_supervisor,
    }.items():
        grupo, _ = Group.objects.get_or_create(name=nombre_grupo)
        grupo.permissions.set(Permission.objects.filter(codename__in=permisos))
