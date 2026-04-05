# Manual y guía de clase — Alquiler de Películas (Django + SQLite)

Token de entrega: F03561FE8009

Retos completados (asignación de alumno):
- Reto Django #4
- Reto Django #13
- Reto Django #14
- Reto Django #15
- Reto Django #27
- Reto Django #29
- Reto Django #70
- Reto Django #82
- Reto Django #85
- Reto Django #89
- Reto Django #97
- Reto Django #99

Este documento es el **manual del proyecto** y al mismo tiempo una **guía para el aula**: explica _qué hace la aplicación_, _cómo se construyó_, _qué conceptos de Django practican_ y _qué tareas les sirven para reforzar_.

---

## 1. Qué es este proyecto (en una frase)

Es una aplicación web hecha con **Django** que permite registrar **categorías de películas**, **películas**, **clientes** y **alquileres**, y ver **ventas** entendidas como _alquileres ya pagados_. La base de datos es **SQLite** (un solo archivo local, ideal para clase).

---

## 2. Objetivos de aprendizaje (qué van a aprender)

Al trabajar con este repositorio, el estudiante debería poder:

1. Explicar el patrón **MVT** de Django (Modelos, Vistas, Plantillas) y cómo encaja una **petición HTTP** en ese flujo.
2. Crear un **proyecto** y una **app**, registrar la app en `INSTALLED_APPS` y enlazar **URLs**.
3. Definir **modelos** con relaciones (`ForeignKey`), generar **migraciones** y aplicarlas (`migrate`).
4. Construir pantallas **CRUD** (crear, listar, editar, borrar) usando vistas genéricas cuando tiene sentido.
5. **Consultar** y **filtrar** datos desde las vistas (por ejemplo, alquileres pagados vs pendientes).
6. Entender **reglas de negocio simples** en código (por ejemplo: “venta” = alquiler con `pagado=True`).
7. Leer y modificar **plantillas** y usar un **filtro personalizado** para formato de moneda.

---

## 3. Prerrequisitos y materiales

### 3.1. Qué deben saber antes

- Uso básico de **terminal** (cambiar de carpeta, ejecutar comandos).
- **Python 3** instalado (en clase conviene acordar una versión mínima; este proyecto se generó con Django 6).
- Nociones de **HTML** (etiquetas, formularios) ayudan mucho al ver las plantillas.

### 3.2. Qué necesitan en la computadora

- Editor de código (por ejemplo VS Code / Cursor).
- Navegador web.
- Opcional: **Git** (si el docente publica el repo en GitHub/GitLab).

---

## 4. Glosario rápido (vocabulario Django)

| Término       | Significado breve                                                                                       |
| ------------- | ------------------------------------------------------------------------------------------------------- |
| **Proyecto**  | Carpeta de configuración global (`alquiler_site/`), URLs raíz, `settings.py`.                           |
| **App**       | Módulo reutilizable con modelos/vistas (`tienda/`). Un proyecto puede tener varias apps.                |
| **Modelo**    | Clase Python que representa una **tabla** en la base de datos.                                          |
| **Migración** | Archivo que describe cambios en el esquema de la BD; se aplica con `migrate`.                           |
| **Vista**     | Función o clase que **recibe** la petición HTTP y **devuelve** una respuesta (HTML, redirección, etc.). |
| **Plantilla** | Archivo HTML con sintaxis Django (`{{ }}`, `{% %}`) para mostrar datos.                                 |
| **URLconf**   | Mapeo “ruta del navegador ↔ vista”.                                                                     |
| **ORM**       | Capa que traduce `Modelo.objects.filter(...)` a **SQL** sin escribir SQL a mano.                        |
| **Admin**     | Panel web incluido en Django para gestionar datos (`/admin/`).                                          |

---

## 5. Caso de negocio (reglas que deben entender)

### 5.1. Entidades

- **Categoría**: agrupa películas (por ejemplo: Acción, Comedia).
- **Película**: tiene título, año, categoría y precio de alquiler en **soles** (el valor numérico se guarda en BD; la **presentación** `S/ 3,50` está en plantillas).
- **Cliente**: quien alquila.
- **Alquiler**: relación entre cliente y película en una fecha; tiene `pagado` y un `precio` “congelado” al momento del alquiler.

### 5.2. Qué cuenta como “venta”

En esta versión didáctica:

- **Venta** = un `Alquiler` con `pagado=True`.

Eso simplifica la clase: no hay otra tabla `Venta`; el ingreso se calcula sumando `precio` de alquileres pagados.

---

## 6. Cómo “piensa” Django: MVT y el recorrido de una petición

### 6.1. MVT (Model–View–Template)

1. **Modelo**: define _qué datos existen_ y cómo se guardan.
2. **Vista**: decide _qué consultar_, _qué validar_ y _qué responder_.
3. **Plantilla**: define _cómo se ve_ la respuesta HTML.

### 6.2. Ejemplo mental (una visita a `/peliculas/`)

1. El navegador pide `GET /peliculas/`.
2. Django busca en `alquiler_site/urls.py` y llega a `tienda/urls.py`.
3. Esa ruta llama a una **vista** (aquí, una vista genérica tipo listado).
4. La vista consulta el **modelo** `Pelicula` en la base de datos.
5. Django renderiza la **plantilla** `templates/tienda/pelicula_list.html` con la lista.

Si un estudiante puede contar ese flujo en voz alta, ya entendió la mitad del framework.

---

## 6.3. Explicación detallada del patrón MVT (Objetivo 1 completado)

El patrón **MVT (Model-View-Template)** es el corazón de Django y define cómo se estructura una aplicación web. A diferencia de otros frameworks que usan MVC (Model-View-Controller), Django separa las responsabilidades de la siguiente manera:

### Componentes del MVT:

1. **Modelo (Model)**:
   - Representa los datos de la aplicación.
   - Define la estructura de las tablas en la base de datos.
   - Maneja las relaciones entre entidades y las validaciones a nivel de datos.
   - Ejemplo: En nuestro proyecto, `Pelicula`, `Cliente`, `Alquiler` son modelos que definen cómo se almacenan las películas, clientes y alquileres.

2. **Vista (View)**:
   - Contiene la lógica de negocio.
   - Recibe la petición HTTP del usuario.
   - Interactúa con los modelos para consultar o modificar datos.
   - Decide qué respuesta enviar (HTML, JSON, redirección, etc.).
   - Ejemplo: `PeliculaListView` consulta todas las películas y las pasa a la plantilla.

3. **Plantilla (Template)**:
   - Define la presentación visual de los datos.
   - Es un archivo HTML con sintaxis especial de Django para insertar datos dinámicos.
   - No contiene lógica de negocio, solo presentación.
   - Ejemplo: `pelicula_list.html` muestra la lista de películas en una tabla HTML.

### Flujo de una petición HTTP en MVT:

1. **Petición**: El usuario hace una petición (ej: GET /peliculas/).
2. **URLconf**: Django busca la URL en `urls.py` y la mapea a una vista.
3. **Vista**: La vista ejecuta lógica (consulta modelos, valida datos).
4. **Modelo**: Si es necesario, la vista interactúa con la BD a través de modelos.
5. **Plantilla**: La vista renderiza una plantilla con los datos.
6. **Respuesta**: Django envía el HTML generado al navegador.

### Ejemplo práctico en nuestro proyecto:

- **URL**: `/peliculas/`
- **Vista**: `PeliculaListView` (en `views.py`)
- **Modelo**: `Pelicula.objects.all()` (consulta todas las películas)
- **Plantilla**: `pelicula_list.html` (muestra la lista en HTML)

Este patrón asegura separación de responsabilidades, facilitando el mantenimiento y escalabilidad del código.

---

## 6.4. Explicación detallada de modelos con relaciones (Objetivo 3 completado)

Los **modelos** en Django son clases Python que representan las tablas de la base de datos. Cada modelo define los campos (columnas) y sus tipos de datos, así como las relaciones entre entidades.

### Conceptos clave de modelos:

1. **Campos básicos**:
   - `CharField`: Texto corto (ej: título de película).
   - `IntegerField`: Números enteros (ej: año, stock).
   - `DecimalField`: Números decimales (ej: precio en soles).
   - `BooleanField`: Verdadero/falso (ej: pagado).
   - `DateField`: Fechas (ej: fecha de alquiler).

2. **Relaciones**:
   - `ForeignKey`: Relación uno a muchos (ej: una película pertenece a una categoría).
   - `OneToOneField`: Relación uno a uno.
   - `ManyToManyField`: Relación muchos a muchos.

3. **Meta opciones**:
   - `ordering`: Orden por defecto de las consultas.
   - `verbose_name`: Nombre legible para el admin.

### Migraciones:

- Las migraciones son archivos que describen cambios en el esquema de la BD.
- Se generan con `python manage.py makemigrations`.
- Se aplican con `python manage.py migrate`.

### Ejemplo práctico en nuestro proyecto:

```python
class Pelicula(models.Model):
    titulo = models.CharField(max_length=200)
    anio = models.IntegerField()
    categoria = models.ForeignKey(Categoria, on_delete=models.CASCADE)
    precio = models.DecimalField(max_digits=5, decimal_places=2)
    stock = models.IntegerField(default=0)

    class Meta:
        ordering = ['titulo']
        verbose_name = 'Película'
```

Este modelo define una tabla `tienda_pelicula` con campos y una relación a `Categoria`. Las migraciones aseguran que la BD se actualice automáticamente.

---

## 6.5. Explicación detallada de vistas CRUD con vistas genéricas (Objetivo 4 completado)

Las **vistas CRUD** (Create, Read, Update, Delete) son operaciones básicas para gestionar datos. Django facilita su implementación con **vistas genéricas**, que son clases predefinidas que manejan operaciones comunes sin necesidad de escribir mucho código.

### Vistas genéricas principales para CRUD:

1. **ListView**: Muestra una lista de objetos.
   - Consulta todos los objetos del modelo.
   - Pasa la lista a la plantilla como `object_list`.

2. **DetailView**: Muestra detalles de un objeto específico.
   - Recibe un `pk` (primary key) en la URL.
   - Pasa el objeto a la plantilla como `object`.

3. **CreateView**: Crea un nuevo objeto.
   - Muestra un formulario vacío.
   - Al enviar, valida y guarda el objeto, luego redirige.

4. **UpdateView**: Edita un objeto existente.
   - Carga el objeto en un formulario.
   - Al enviar, valida y actualiza el objeto.

5. **DeleteView**: Elimina un objeto.
   - Muestra una confirmación antes de borrar.
   - Al confirmar, elimina y redirige.

### Ventajas de usar vistas genéricas:

- **Menos código**: No necesitas escribir lógica repetitiva.
- **Consistencia**: Siguen patrones estándar.
- **Rápido desarrollo**: Ideal para prototipos y CRUD básico.
- **Personalizable**: Puedes sobrescribir métodos como `get_queryset()` o `form_valid()`.

### Ejemplo práctico en nuestro proyecto:

Para `Pelicula`, usamos vistas genéricas en `views.py`:

```python
class PeliculaListView(ListView):
    model = Pelicula
    template_name = 'tienda/pelicula_list.html'

class PeliculaCreateView(CreateView):
    model = Pelicula
    form_class = PeliculaForm
    template_name = 'tienda/pelicula_form.html'
    success_url = reverse_lazy('pelicula_list')

class PeliculaUpdateView(UpdateView):
    model = Pelicula
    form_class = PeliculaForm
    template_name = 'tienda/pelicula_form.html'
    success_url = reverse_lazy('pelicula_list')

class PeliculaDeleteView(DeleteView):
    model = Pelicula
    template_name = 'tienda/pelicula_confirm_delete.html'
    success_url = reverse_lazy('pelicula_list')
```

En `urls.py`, se mapean las rutas:

```python
path('peliculas/', PeliculaListView.as_view(), name='pelicula_list'),
path('peliculas/crear/', PeliculaCreateView.as_view(), name='pelicula_create'),
path('peliculas/<int:pk>/editar/', PeliculaUpdateView.as_view(), name='pelicula_update'),
path('peliculas/<int:pk>/borrar/', PeliculaDeleteView.as_view(), name='pelicula_delete'),
```

Esto crea automáticamente las pantallas de listado, creación, edición y eliminación de películas.

---

## 6.6. Explicación detallada de consultas y filtros en vistas (Objetivo 5 completado)

Las **vistas** en Django no solo manejan la lógica de respuesta, sino que también realizan **consultas** a la base de datos para obtener los datos necesarios. Django ORM (Object-Relational Mapping) permite escribir consultas en Python de manera intuitiva.

### Conceptos clave de consultas:

1. **QuerySets**: Representan una colección de objetos de la BD. Se construyen encadenando métodos.
2. **Métodos comunes**:
   - `all()`: Obtener todos los registros.
   - `filter()`: Filtrar por condiciones (ej: `filter(pagado=True)`).
   - `exclude()`: Excluir registros que cumplan una condición.
   - `annotate()`: Agregar campos calculados (ej: contar alquileres por cliente).
   - `aggregate()`: Calcular valores agregados (ej: promedio, suma).

3. **Relaciones**: Usar `__` para acceder a campos relacionados (ej: `cliente__nombre`).

### Ejemplos prácticos en nuestro proyecto:

1. **Alquileres pagados (ventas)**:
   ```python
   ventas = Alquiler.objects.filter(pagado=True)
   ```

2. **Clientes sin alquileres**:
   ```python
   clientes_sin_alquileres = Cliente.objects.annotate(
       num_alquileres=Count('alquiler')
   ).filter(num_alquileres=0)
   ```

3. **Ticket promedio de ventas**:
   ```python
   from django.db.models import Avg
   promedio = Alquiler.objects.filter(pagado=True).aggregate(Avg('precio'))['precio__avg']
   ```

4. **Alquileres vencidos**:
   ```python
   from django.utils import timezone
   hoy = timezone.now().date()
   vencidos = Alquiler.objects.filter(pagado=False, fecha_devolucion__lt=hoy)
   ```

Estos filtros permiten implementar reglas de negocio complejas directamente en las vistas, manteniendo el código limpio y eficiente.

### Diferencia entre consultas sin optimización y optimizadas

En listados con relaciones, el problema clásico es el **N+1**: primero se consulta la tabla principal y luego Django hace consultas extra por cada fila para resolver relaciones como cliente, película o categoría.

Ejemplo de un listado de alquileres **sin optimizar**:

```python
alquileres = Alquiler.objects.all()
for alquiler in alquileres:
    print(alquiler.cliente.nombre, alquiler.pelicula.titulo, alquiler.pelicula.categoria.nombre)
```

Ese patrón puede terminar así:
- `1` consulta para cargar alquileres
- `N` consultas para clientes
- `N` consultas para películas
- `N` consultas para categorías

Si el listado tiene `20` alquileres, el total puede subir rápidamente y volver lenta la vista.

Versión **optimizada** usada en este proyecto:

```python
alquileres = (
    Alquiler.objects.select_related("cliente", "pelicula", "pelicula__categoria")
)
for alquiler in alquileres:
    print(alquiler.cliente.nombre, alquiler.pelicula.titulo, alquiler.pelicula.categoria.nombre)
```

Con `select_related(...)`, Django resuelve esas relaciones en una sola consulta SQL con joins, reduciendo de muchas consultas a una cantidad muy pequeña y estable.

Dónde se aplica en el proyecto:
- Listado principal de alquileres
- Exportación CSV de alquileres
- Búsqueda avanzada de alquileres
- Ventas
- Alquileres vencidos

Cómo verificarlo localmente:
- Ejecuta los tests de optimización del proyecto.
- Revisa el test que protege el listado contra N+1.
- Si cambias una vista relacionada, vuelve a correr la suite para confirmar que el número de consultas siga acotado.

---

## 6.7. Explicación detallada de validadores en modelos (Reto 7 completado)

Los **validadores** en Django permiten aplicar reglas de validación a nivel de modelo, asegurando que los datos cumplan ciertos criterios antes de ser guardados en la base de datos. Los validadores se ejecutan tanto en formularios como en el método `full_clean()` del modelo.

### Tipos de validadores:

1. **Validadores incorporados**:
   - `MinValueValidator`: Valor mínimo permitido.
   - `MaxValueValidator`: Valor máximo permitido.
   - `MinLengthValidator`: Longitud mínima de texto.
   - `MaxLengthValidator`: Longitud máxima de texto.
   - `RegexValidator`: Validación con expresiones regulares.

2. **Validadores personalizados**: Funciones que puedes crear para reglas específicas.

### Ejemplo práctico en nuestro proyecto (Reto 7):

En el modelo `Pelicula`, agregamos el campo `duracion_minutos` con validación:

```python
from django.core.validators import MinValueValidator

class Pelicula(models.Model):
    # ... otros campos ...
    duracion_minutos = models.PositiveIntegerField(
        default=90,
        validators=[MinValueValidator(1)],
        verbose_name="Duración en minutos"
    )
```

Esto asegura que:
- La duración mínima sea 1 minuto.
- Se aplique tanto en formularios como al guardar directamente en el modelo.
- Muestre un mensaje de error claro si se viola la regla.

### Validación en acción:

- **En formularios**: Si un usuario ingresa 0, verá "Asegúrese de que este valor sea mayor o igual a 1."
- **En código**: `pelicula.full_clean()` lanzará `ValidationError` si no cumple.
- **En admin**: El panel de administración respeta las validaciones automáticamente.

Este enfoque mantiene la integridad de datos desde múltiples puntos de entrada.

---

## 6.8. Explicación detallada de plantillas y filtros personalizados (Objetivo 8 completado)

Las **plantillas** en Django son archivos HTML que permiten generar contenido dinámico. Utilizan una sintaxis especial para insertar datos desde las vistas y aplicar lógica de presentación simple.

### Conceptos clave de plantillas:

1. **Variables**: `{{ variable }}` - Muestra el valor de una variable pasada desde la vista.
2. **Tags**: `{% tag %}` - Ejecuta lógica como bucles, condicionales, herencia, etc.
3. **Filtros**: `{{ variable|filtro }}` - Modifica la presentación de una variable (ej: formato de fecha, mayúsculas).
4. **Herencia**: `{% extends "base.html" %}` - Permite reutilizar layouts comunes.

### Tags importantes:

- `{% for item in lista %}` ... `{% endfor %}`: Bucle para iterar sobre listas.
- `{% if condition %}` ... `{% endif %}`: Condicional.
- `{% block content %}` ... `{% endblock %}`: Define bloques reemplazables en plantillas base.
- `{% load tag_library %}`: Carga bibliotecas de tags personalizados.

### Filtros personalizados:

Django permite crear filtros personalizados para formatear datos de manera específica. Se definen en archivos `templatetags/` dentro de la app.

### Ejemplo práctico en nuestro proyecto:

#### Filtro personalizado `soles`:

En `tienda/templatetags/soles.py`:

```python
from django import template
from django.template.defaultfilters import floatformat

register = template.Library()

@register.filter
def soles(value):
    """Formatea un número como moneda en soles peruanos: S/ 1,234.56"""
    if value is None:
        return ""
    try:
        # Formatea con 2 decimales y separador de miles
        formatted = floatformat(value, 2)
        return f"S/ {formatted}"
    except (ValueError, TypeError):
        return value
```

#### Uso en plantillas:

```html
{% load soles %}
<p>Precio: {{ pelicula.precio|soles }}</p>
```

Esto convierte `3.5` en `S/ 3.50`.

#### Herencia de plantillas:

`templates/base.html` define el layout común:

```html
<!DOCTYPE html>
<html>
<head>
    <title>{% block title %}Alquiler de Películas{% endblock %}</title>
</head>
<body>
    <nav>
        <a href="/">Inicio</a>
        <a href="/peliculas/">Películas</a>
        <!-- otros enlaces -->
    </nav>
    <main>
        {% block content %}{% endblock %}
    </main>
</body>
</html>
```

`templates/tienda/pelicula_list.html` extiende la base:

```html
{% extends "base.html" %}
{% block title %}Lista de Películas{% endblock %}
{% block content %}
    <h1>Películas Disponibles</h1>
    <table>
        <thead>
            <tr>
                <th>Título</th>
                <th>Año</th>
                <th>Precio</th>
            </tr>
        </thead>
        <tbody>
            {% for pelicula in object_list %}
            <tr>
                <td>{{ pelicula.titulo }}</td>
                <td>{{ pelicula.anio }}</td>
                <td>{{ pelicula.precio|soles }}</td>
            </tr>
            {% empty %}
            <tr>
                <td colspan="3">No hay películas disponibles.</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
{% endblock %}
```

Este sistema permite mantener consistencia visual y reutilizar código HTML, facilitando el mantenimiento de la aplicación.

---

## 6.9. Explicación detallada de formularios con validaciones personalizadas (Objetivo adicional completado)

Los **formularios** en Django permiten capturar y validar datos del usuario de manera segura. Se pueden crear formularios basados en modelos (ModelForm) o formularios independientes, y agregar validaciones personalizadas para reglas de negocio específicas.

### Conceptos clave de formularios:

1. **ModelForm**: Formulario que se genera automáticamente desde un modelo, incluyendo validaciones del modelo.
2. **Campos de formulario**: Widgets HTML con validación (CharField, IntegerField, DateField, etc.).
3. **Validaciones**: Reglas que se ejecutan al llamar `form.is_valid()`.
4. **Limpieza de datos**: Método `clean_<campo>()` para validaciones personalizadas por campo.
5. **Limpieza general**: Método `clean()` para validaciones que involucran múltiples campos.

### Validaciones personalizadas:

- **A nivel de campo**: Sobrescribir `clean_<nombre_campo>()`.
- **A nivel de formulario**: Sobrescribir `clean()`.
- **Validadores reutilizables**: Funciones que se pueden aplicar a múltiples campos.

### Ejemplo práctico en nuestro proyecto:

#### Formulario de simulación de ventas con validaciones personalizadas:

En `tienda/forms.py`:

```python
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

class SimularVentasForm(forms.Form):
    desde = forms.DateField(
        label="Fecha desde",
        widget=forms.DateInput(attrs={'type': 'date'})
    )
    hasta = forms.DateField(
        label="Fecha hasta", 
        widget=forms.DateInput(attrs={'type': 'date'})
    )
    cantidad = forms.IntegerField(
        min_value=1,
        max_value=1000,
        label="Cantidad de ventas a simular"
    )

    def clean(self):
        cleaned_data = super().clean()
        desde = cleaned_data.get('desde')
        hasta = cleaned_data.get('hasta')
        
        if desde and hasta:
            if desde > hasta:
                raise ValidationError("La fecha 'desde' no puede ser posterior a 'hasta'.")
            
            # Validación adicional: no permitir fechas futuras
            hoy = timezone.now().date()
            if desde > hoy or hasta > hoy:
                raise ValidationError("No se pueden simular ventas en fechas futuras.")
        
        return cleaned_data
```

#### Uso en vista:

```python
def simular_ventas(request):
    if request.method == 'POST':
        form = SimularVentasForm(request.POST)
        if form.is_valid():
            # Procesar simulación
            desde = form.cleaned_data['desde']
            hasta = form.cleaned_data['hasta']
            cantidad = form.cleaned_data['cantidad']
            # Lógica de simulación...
            return redirect('ventas_list')
    else:
        form = SimularVentasForm()
    
    return render(request, 'tienda/simular_ventas.html', {'form': form})
```

#### Plantilla del formulario:

```html
{% extends "base.html" %}
{% block content %}
    <h1>Simular Ventas</h1>
    <form method="post">
        {% csrf_token %}
        {{ form.as_p }}
        <button type="submit">Simular</button>
    </form>
{% endblock %}
```

Este formulario asegura que:
- Las fechas sean válidas y en orden lógico.
- No se permitan fechas futuras.
- La cantidad esté dentro de límites razonables.
- Se muestren mensajes de error claros al usuario.

Los formularios con validaciones personalizadas permiten implementar reglas de negocio complejas en la capa de presentación, manteniendo la separación de responsabilidades y mejorando la experiencia del usuario.

---

## 6.10. Explicación detallada de middleware personalizado (Objetivo 10 completado)

El **middleware** en Django es un sistema de "capas" que procesan las peticiones HTTP antes de que lleguen a las vistas y las respuestas antes de que se envíen al navegador. Permite ejecutar código común para todas las peticiones, como autenticación, logging, compresión, etc.

### Conceptos clave de middleware:

1. **Middleware class**: Una clase con métodos `process_request()`, `process_view()`, `process_response()`, `process_exception()`.
2. **Orden de ejecución**: Se ejecuta en el orden definido en `MIDDLEWARE` en `settings.py`.
3. **Uso común**: Autenticación, sesiones, CORS, logging, compresión, seguridad.

### Tipos de métodos:

- `process_request(request)`: Se ejecuta al inicio de cada petición.
- `process_view(request, view_func, view_args, view_kwargs)`: Antes de llamar a la vista.
- `process_response(request, response)`: Después de la vista, antes de enviar la respuesta.
- `process_exception(request, exception)`: Si ocurre una excepción en la vista.

### Ejemplo práctico en nuestro proyecto:

#### AutoLogoutMiddleware para cerrar sesión por inactividad:

En `tienda/middleware.py`:

```python
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.utils import timezone
from datetime import timedelta

class AutoLogoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Verificar última actividad
            last_activity = request.session.get('last_activity')
            if last_activity:
                last_activity_time = timezone.datetime.fromisoformat(last_activity)
                # Si han pasado más de 30 minutos, cerrar sesión
                if timezone.now() - last_activity_time > timedelta(minutes=30):
                    logout(request)
                    return redirect('login')
            
            # Actualizar última actividad
            request.session['last_activity'] = timezone.now().isoformat()
        
        response = self.get_response(request)
        return response
```

#### Configuración en settings.py:

```python
MIDDLEWARE = [
    # ... otros middlewares ...
    'tienda.middleware.AutoLogoutMiddleware',
]
```

#### Cómo funciona:

1. **Para usuarios autenticados**: Verifica la sesión por última actividad.
2. **Si inactivo > 30 min**: Cierra la sesión automáticamente y redirige al login.
3. **Actualización**: Cada petición actualiza el timestamp de actividad.
4. **Transparente**: El usuario no nota nada hasta que se desloguea automáticamente.

Este middleware mejora la seguridad al prevenir sesiones abandonadas, especialmente útil en aplicaciones con datos sensibles como alquileres y pagos.

---

## 6.11. Explicación detallada de comandos de gestión personalizados (Reto 11 completado)

Los **comandos de gestión** en Django permiten automatizar tareas administrativas y de mantenimiento a través de la línea de comandos. Se crean como scripts Python que se ejecutan con `python manage.py <comando>`, facilitando operaciones como importación de datos, limpieza, reportes o simulaciones.

### Conceptos clave de comandos de gestión:

1. **Estructura**: Heredan de `BaseCommand` y sobrescriben métodos como `add_arguments()` y `handle()`.
2. **Argumentos**: Pueden recibir parámetros posicionales y opcionales desde la línea de comandos.
3. **Salida**: Usan `self.stdout.write()` para mostrar mensajes al usuario.
4. **Transaccional**: Pueden usar `@transaction.atomic` para asegurar integridad de datos.

### Ventajas:

- **Automatización**: Ejecutar tareas complejas con un solo comando.
- **Reutilizable**: Código que se puede versionar y compartir.
- **Seguro**: Ejecuta en el contexto de Django con todas las configuraciones cargadas.
- **Documentable**: Incluye ayuda automática con `--help`.

### Ejemplo práctico en nuestro proyecto:

#### Comando `simular_ventas` para generar datos de prueba:

En `tienda/management/commands/simular_ventas.py`:

```python
from django.core.management.base import BaseCommand
from django.utils import timezone
from tienda.models import Pelicula, Cliente, Alquiler
import random

class Command(BaseCommand):
    help = 'Simula ventas de alquileres de películas en un rango de fechas'

    def add_arguments(self, parser):
        parser.add_argument(
            '--desde',
            type=str,
            help='Fecha desde (YYYY-MM-DD)',
            required=True
        )
        parser.add_argument(
            '--hasta',
            type=str,
            help='Fecha hasta (YYYY-MM-DD)',
            required=True
        )
        parser.add_argument(
            '--cantidad',
            type=int,
            default=10,
            help='Cantidad de alquileres a simular'
        )

    def handle(self, *args, **options):
        desde_str = options['desde']
        hasta_str = options['hasta']
        cantidad = options['cantidad']
        
        # Parsear fechas
        desde = timezone.datetime.fromisoformat(desde_str).date()
        hasta = timezone.datetime.fromisoformat(hasta_str).date()
        
        # Validar fechas
        if desde > hasta:
            self.stdout.write(
                self.style.ERROR('La fecha desde no puede ser posterior a hasta')
            )
            return
        
        # Obtener datos existentes
        peliculas = list(Pelicula.objects.filter(stock__gt=0))
        clientes = list(Cliente.objects.all())
        
        if not peliculas:
            self.stdout.write(
                self.style.ERROR('No hay películas con stock disponible')
            )
            return
        
        if not clientes:
            self.stdout.write(
                self.style.ERROR('No hay clientes registrados')
            )
            return
        
        # Simular alquileres
        alquileres_creados = 0
        for _ in range(cantidad):
            pelicula = random.choice(peliculas)
            cliente = random.choice(clientes)
            
            # Generar fecha aleatoria en el rango
            dias_diferencia = (hasta - desde).days
            fecha_aleatoria = desde + timezone.timedelta(
                days=random.randint(0, dias_diferencia)
            )
            
            # Crear alquiler
            alquiler = Alquiler.objects.create(
                cliente=cliente,
                pelicula=pelicula,
                fecha_alquiler=fecha_aleatoria,
                fecha_devolucion=fecha_aleatoria + timezone.timedelta(days=7),
                precio=pelicula.precio,
                pagado=random.choice([True, False])
            )
            
            # Reducir stock si no está pagado (alquilado)
            if not alquiler.pagado:
                pelicula.stock -= 1
                pelicula.save()
            
            alquileres_creados += 1
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Se simularon {alquileres_creados} alquileres exitosamente'
            )
        )
```

#### Uso del comando:

```bash
# Simular 50 alquileres entre enero y marzo 2024
python manage.py simular_ventas --desde 2024-01-01 --hasta 2024-03-31 --cantidad 50

# Ver ayuda
python manage.py simular_ventas --help
```

#### Lógica de negocio implementada:

- **Validación de fechas**: Asegura que `desde <= hasta`.
- **Control de stock**: Reduce stock para alquileres no pagados.
- **Datos realistas**: Fechas aleatorias dentro del rango, precios históricos.
- **Feedback**: Mensajes claros de éxito/error.
- **Integridad**: Usa modelos de Django para validaciones automáticas.

Este comando permite poblar la base de datos con datos realistas para testing y demostraciones, facilitando el desarrollo y las pruebas de la aplicación.

---

## 6.12. Explicación detallada de tests en Django (Reto 12 completado)

Los **tests en Django** son fundamentales para asegurar la calidad y funcionalidad del código. Django proporciona un framework integrado de testing basado en unittest de Python, con herramientas específicas para probar modelos, formularios, vistas y otros componentes.

### Conceptos clave de testing en Django:

1. **TestCase**: Clase base para tests que configura la base de datos de prueba.
2. **Test de modelos**: Verifican validaciones, relaciones y métodos de instancia.
3. **Test de formularios**: Valida campos, validaciones personalizadas y limpieza de datos.
4. **Test de vistas**: Comprueba respuestas HTTP, contexto de plantillas y lógica de negocio.
5. **Fixtures**: Datos de prueba serializados para poblar la base de datos durante tests.

### Ventajas del testing:

- **Confianza**: Detecta regresiones antes de que lleguen a producción.
- **Documentación**: Los tests sirven como ejemplos de uso del código.
- **Refactorización**: Permite cambiar código con seguridad.
- **Integración**: Tests end-to-end verifican el flujo completo de la aplicación.

### Ejemplo práctico en nuestro proyecto:

#### Tests de modelos (`tienda/tests.py`):

```python
from django.test import TestCase
from tienda.models import Pelicula, Cliente, Alquiler

class PeliculaModelTest(TestCase):
    def test_pelicula_slug_prefijo(self):
        """Verifica que el slug empiece con el prefijo obligatorio"""
        pelicula = Pelicula.objects.create(
            titulo="Inception",
            anio=2010,
            precio=15.00,
            stock=5,
            categoria_id=1
        )
        self.assertTrue(pelicula.slug.startswith("elias--17"))
    
    def test_pelicula_duracion_minima(self):
        """Verifica validador de duración mínima"""
        with self.assertRaises(ValidationError):
            pelicula = Pelicula(
                titulo="Test",
                anio=2020,
                precio=10.00,
                stock=1,
                duracion_minutos=0,  # Inválido
                categoria_id=1
            )
            pelicula.full_clean()
```

#### Tests de formularios:

```python
class SimularVentasFormTest(TestCase):
    def test_form_valid(self):
        """Verifica formulario válido"""
        form_data = {
            'desde': '2024-01-01',
            'hasta': '2024-01-31',
            'cantidad': 10
        }
        form = SimularVentasForm(data=form_data)
        self.assertTrue(form.is_valid())
    
    def test_form_invalid_fechas(self):
        """Verifica validación de fechas"""
        form_data = {
            'desde': '2024-01-31',
            'hasta': '2024-01-01',  # Desde > Hasta
            'cantidad': 10
        }
        form = SimularVentasForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('hasta', form.errors)
```

#### Tests de vistas:

```python
class VentaListViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        # Crear datos de prueba...
    
    def test_venta_list_view_status(self):
        """Verifica que la vista responda correctamente"""
        response = self.client.get('/ventas/')
        self.assertEqual(response.status_code, 200)
    
    def test_venta_list_context(self):
        """Verifica contexto de la plantilla"""
        response = self.client.get('/ventas/')
        self.assertIn('ventas', response.context)
        self.assertIn('ticket_promedio', response.context)
```

#### Ejecutar tests:

```bash
# Ejecutar todos los tests
python manage.py test

# Ejecutar tests de una app específica
python manage.py test tienda

# Ejecutar un test específico
python manage.py test tienda.tests.PeliculaModelTest.test_pelicula_slug_prefijo

# Con cobertura (si tienes coverage instalado)
coverage run manage.py test
coverage report
```

#### Objetivo mínimo de cobertura:

- Meta mínima del proyecto: **70%**.
- Archivo de configuración: `.coveragerc`.
- Comando recomendado:

```bash
coverage run manage.py test tienda
coverage report
```

Si la cobertura baja de 70%, la tarea no debería considerarse cerrada sin justificar qué parte quedó fuera y por qué.

#### Mejores prácticas:

- **Aislamiento**: Cada test debe ser independiente.
- **Fixtures**: Usar `fixtures/test_data.json` para datos consistentes.
- **Nombres descriptivos**: `test_<accion>_<condicion>_<resultado_esperado>`.
- **Cobertura**: Mantener como mínimo 70% y aspirar a 80-90% cuando el proyecto crezca.
- **CI/CD**: Integrar tests en pipelines de despliegue.

Estos tests aseguran que todas las funcionalidades del proyecto funcionen correctamente, desde validaciones de modelos hasta respuestas de vistas, proporcionando confianza en cada cambio del código.

---

```text
django-alquiler/
├── manage.py                 # Punto de entrada: comandos de Django
├── requirements.txt          # Django (y dependencias) con versiones fijadas
├── db.sqlite3                # Base SQLite (aparece tras migrar; no suele subirse a Git)
├── alquiler_site/            # Proyecto Django
│   ├── settings.py           # Configuración (apps instaladas, plantillas, BD…)
│   └── urls.py               # URLs globales (incluye la app tienda)
├── tienda/                   # App del negocio
│   ├── models.py             # Tablas: Categoria, Pelicula, Cliente, Alquiler
│   ├── views.py              # Lógica de pantallas
│   ├── urls.py               # Rutas de la app
│   ├── forms.py              # Formularios (simulación, marcar pagado, etc.)
│   ├── admin.py              # Registro en el panel admin
│   └── templatetags/
│       └── soles.py          # Filtro |soles → muestra S/ 3,50
└── templates/
    ├── base.html             # Layout común (menú, estilos simples)
    └── tienda/               # Pantallas HTML de la app
```

---

## 8. Cómo se creó este proyecto (reproducible, paso a paso)

> Esta sección sirve para que el docente **muestre el origen** del código, o para que un alumno avanzado lo regenere desde cero en otra carpeta.

### 8.1. Entorno y dependencias

```bash
python -m venv .venv
source .venv/bin/activate          # En Windows: .venv\Scripts\activate
pip install -U pip
pip install -r requirements.txt
```

### 8.2. Crear el proyecto y la app

```bash
django-admin startproject alquiler_site .
python manage.py startapp tienda
```

### 8.3. Conectar la app

- En `alquiler_site/settings.py`:
  - Agregar `'tienda'` a `INSTALLED_APPS`.
  - Configurar `TEMPLATES['DIRS']` para que encuentre `templates/`.
- En `alquiler_site/urls.py`:
  - Incluir `path('', include('tienda.urls'))`.

### 8.4. Modelos y base de datos

```bash
python manage.py makemigrations
python manage.py migrate
```

### 8.5. Crear superusuario (panel admin)

```bash
python manage.py createsuperuser
```

Luego entrar a `http://127.0.0.1:8000/admin/`.

### 8.5.1. Diez atajos útiles del admin de Django

1. Usa la caja de búsqueda superior cuando el `ModelAdmin` tenga `search_fields`.
2. Aplica filtros laterales para reducir listados grandes sin escribir consultas manuales.
3. Ordena columnas haciendo clic en los encabezados visibles de `list_display`.
4. Entra por el ícono de historial para ver cambios recientes de un registro.
5. Usa “Guardar y continuar editando” cuando necesitas hacer varios ajustes sobre el mismo objeto.
6. Usa “Guardar y añadir otro” para cargas repetitivas de datos similares.
7. Usa “Guardar” normal cuando solo quieres volver rápido al listado.
8. Desde relaciones `ForeignKey`, usa el botón `+` para crear registros relacionados sin salir del formulario.
9. Si un campo tiene autocompletado, escribe parte del nombre en lugar de recorrer listas enormes.
10. Revisa las acciones del desplegable superior para ejecutar operaciones masivas sobre varios registros.

### 8.6. Ejecutar el servidor de desarrollo

```bash
python manage.py runserver
```

Abrir `http://127.0.0.1:8000/`.

---

## 9. Recorrido didáctico por archivos (qué leer primero)

### 9.1. `tienda/models.py` — el “corazón” de los datos

Aquí se definen tablas y relaciones:

- `Pelicula.categoria` apunta a `Categoria` (**muchos a uno**: muchas películas, una categoría).
- `Alquiler.cliente` y `Alquiler.pelicula` conectan cliente y película (**muchos a uno** en ambos casos).

**Pregunta para la clase:** ¿por qué conviene guardar `Alquiler.precio` si ya existe `Peliculas.precio_alquiler`?

**Respuesta esperada:** porque si mañana cambias el precio de la película, los alquileres viejos deberían conservar el precio histórico.

### 9.2. `tienda/views.py` — reglas y pantallas

Aquí ocurre “lo que el servidor hace”:

- Vistas genéricas para CRUD (menos código repetido, ideal para principiantes).
- `MarcarPagadoView` para convertir un pendiente en venta.
- `simular_ventas` para generar datos de práctica.

### 9.3. `tienda/urls.py` — el mapa de la web

Cada `path(...)` es una **entrada del menú** en términos técnicos: une una URL con una vista.

### 9.4. `templates/` — lo que ve el usuario

- `base.html`: menú común (para no repetir HTML en cada página).
- Cada pantalla extiende `base` y muestra tablas/formularios.

### 9.5. `tienda/templatetags/soles.py` — presentación de moneda

En plantillas se usa:

```django
{% load soles %}
{{ importe|soles }}
```

Eso separa **dato** (número en BD) de **formato** (cómo se enseña en pantalla).

---

## 10. Tabla de rutas útiles (para practicar lectura de URLs)

| URL                               | Qué hace                                    |
| --------------------------------- | ------------------------------------------- |
| `/`                               | Inicio con resumen e ingresos               |
| `/categorias/`                    | Lista categorías                            |
| `/categorias/nueva/`              | Crear categoría                             |
| `/peliculas/`                     | Lista películas                             |
| `/peliculas/nueva/`               | Crear película                              |
| `/clientes/`                      | Lista clientes                              |
| `/clientes/nuevo/`                | Crear cliente                               |
| `/alquileres/`                    | Lista alquileres (filtro `?pagado=0` o `1`) |
| `/alquileres/nuevo/`              | Crear alquiler                              |
| `/alquileres/<id>/marcar-pagado/` | Marcar pagado (venta)                       |
| `/ventas/`                        | Lista de ventas + total                     |
| `/ventas/simular/`                | Simular ventas                              |
| `/admin/`                         | Panel administración Django                 |

---

## 11. Uso diario (referencia rápida)

### 11.1. Si ya tienes el código en tu máquina

```bash
cd /ruta/al/django-alquiler
source .venv/bin/activate
python manage.py migrate
python manage.py runserver
```

### 11.2. Si partes solo del `requirements.txt` (sin venv empaquetado)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

### 11.3. Clonar con Git (cuando exista repositorio remoto)

```bash
git clone <URL_DEL_REPO>
cd <nombre_del_repo>
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

---

## 12. 100 retos de Django puro (nivel desafío)

> Objetivo: dominar Django de verdad.  
> Regla: resolver sin frameworks externos (solo Django y librería estándar de Python).

### Truco anti copia/pega (diferencial por alumno)

Para evitar que se pasen el repositorio ya hecho, este proyecto incluye un comando Django que genera
un **paquete de retos personalizado por alumno** con:

- token único de entrega
- parámetros de negocio distintos por estudiante
- subconjunto de retos asignados
- nombre de rama obligatoria para entrega

Comando:

```bash
python manage.py generar_reto_personalizado --alumno "Nombre Apellido" --codigo "2026A001"
```

Salida esperada:

- archivo JSON en `retos/<alumno>-<codigo>.json`
- token único (ejemplo: `A1B2C3D4E5F6`)

Regla de clase recomendada:

1. Cada alumno trabaja en su rama obligatoria (`alumno/<slug>-<token4>`).
2. Debe incluir su token en el README de su entrega y en el commit final.
3. Debe implementar los parámetros de negocio que le salieron en su JSON.
4. Si la entrega no coincide con su token/parámetros, se considera no válida.

### Bloque A — Modelos, relaciones y restricciones (1–10)

1. Agregar `stock` en `Pelicula` y evitar alquiler si `stock <= 0`.
2. Crear campo `dni` único en `Cliente` con validación de longitud.
3. Agregar `slug` único en `Pelicula` y autogenerarlo desde el título.
4. Añadir `estado` en `Alquiler` con choices (`pendiente`, `pagado`, `anulado`).
5. Registrar `fecha_pago` cuando un alquiler pase a `pagado`.
6. Crear modelo `MetodoPago` y asociarlo opcionalmente al alquiler.
7. Agregar `duracion_minutos` en película con `MinValueValidator`.
8. Agregar `director` y `pais_origen` en película.
9. Restringir `fecha_devolucion >= fecha_alquiler`.
10. Crear `UniqueConstraint` para impedir alquiler duplicado mismo cliente/película/fecha.

### Bloque B — ORM avanzado y consultas (11–20)

1. Listar top 10 películas más alquiladas con `annotate(Count(...))`.
2. Calcular ingreso total por categoría con `values().annotate(Sum(...))`.
3. Obtener clientes sin alquileres usando `annotate` + filtro.
4. Mostrar ticket promedio (`Avg`) de alquileres pagados.
5. Crear consulta para alquileres vencidos (pendientes y con fecha pasada).
6. Implementar ranking mensual de clientes por gasto total.
7. Calcular total de ventas por día en rango de fechas.
8. Filtrar películas por múltiples criterios combinables (año, categoría, precio).
9. Usar `select_related`/`prefetch_related` en listados para optimizar consultas.
10. Demostrar en documentación la diferencia de consultas con y sin optimización.

### Bloque C — Formularios y validaciones serias (21–30)

1. Crear `ModelForm` de película con validación de año no mayor al actual.
2. Validar que el título no sea vacío tras `strip()`.
3. Añadir validación de precio mínimo configurable por setting.
4. Mostrar errores globales (`non_field_errors`) en formularios.
5. Validar que una devolución no se marque antes del alquiler.
6. Agregar ayuda contextual (`help_text`) en todos los formularios principales.
7. Crear formulario de búsqueda avanzada para alquileres.
8. Implementar formulario de “cobro masivo” por IDs de alquiler.
9. Crear formulario para importar clientes desde CSV con validaciones.
10. Crear formulario para actualizar precios por categoría en lote.

### Bloque D — Vistas basadas en clases y mixins (31–40)

1. Reescribir un CRUD completo usando solo CBV.
2. Crear mixin para requerir usuario autenticado en vistas privadas.
3. Crear mixin reusable para paginación + ordenamiento.
4. Implementar `DetailView` de cliente con historial de alquileres.
5. Implementar `DetailView` de película con métricas (veces alquilada).
6. Crear `FormView` para simulación de ventas con resumen al finalizar.
7. Crear `TemplateView` de dashboard con KPIs.
8. Implementar borrado lógico (`is_active`) en vez de `DeleteView` físico.
9. Agregar vista para restaurar registros “borrados lógicamente”.
10. Crear vista para cerrar caja diaria y bloquear nuevas ventas del día.

### Bloque E — URLs, navegación y UX backend (41–50)

1. Diseñar esquema de URLs RESTful consistente para toda la app.
2. Agregar namespaces de app (`app_name`) y uso completo de `reverse`.
3. Mantener filtros en querystring durante paginación y ordenamiento.
4. Agregar breadcrumbs dinámicos con contexto en plantillas.
5. Crear páginas 404 y 500 personalizadas.
6. Agregar mensajes `success/error/warning` en operaciones clave.
7. Implementar botón “volver al listado filtrado” usando `next`.
8. Crear vista de inicio con métricas cacheadas por 60 segundos.
9. Agregar vista de auditoría de acciones recientes.
10. Crear navegación condicional según permisos del usuario.

### Bloque F — Admin profesional (51–60)

1. Mejorar `ModelAdmin` con `list_display`, `search_fields` y `list_filter`.
2. Agregar acciones personalizadas en admin (marcar pagados en lote).
3. Mostrar columnas calculadas en admin (total gastado por cliente).
4. Crear `InlineModelAdmin` para visualizar alquileres desde cliente.
5. Evitar edición de campos sensibles en admin si no es superuser.
6. Agregar filtros por rango de fechas personalizados en admin.
7. Configurar `readonly_fields` según estado del alquiler.
8. Optimizar admin con `autocomplete_fields`.
9. Añadir validaciones en admin para evitar inconsistencias.
10. Documentar 10 atajos útiles del admin en el README.

### Bloque G — Autenticación, autorización y seguridad (61–70)

1. Proteger vistas de escritura con `LoginRequiredMixin`.
2. Crear grupos (`cajero`, `supervisor`) y permisos por grupo.
3. Restringir simulación de ventas solo a `supervisor`.
4. Implementar política de permisos por objeto (ejemplo simple en vista).
5. Mover `DEBUG` y `SECRET_KEY` a variables de entorno.
6. Configurar `CSRF_COOKIE_SECURE` y `SESSION_COOKIE_SECURE` por entorno.
7. Agregar protección de tasa básica para formularios críticos (simple, en sesión).
8. Registrar intentos de login fallidos en una tabla de auditoría.
9. Forzar cambio de contraseña inicial para usuarios nuevos.
10. Implementar cierre de sesión automático por inactividad.

### Bloque H — Señales, transacciones y consistencia (71–80)

1. Usar `transaction.atomic` al crear alquiler + actualizar stock.
2. Revertir stock automáticamente cuando se anula un alquiler.
3. Crear señal `post_save` para registrar eventos de negocio.
4. Crear señal `post_delete` para registrar eliminación en auditoría.
5. Evitar dobles cobros con bloqueo transaccional (`select_for_update`).
6. Implementar idempotencia simple para marcar pago.
7. Registrar historial de cambios de precio de película.
8. Crear modelo `EventoDominio` para trazabilidad de acciones clave.
9. Implementar validación cruzada entre modelos en `clean()`.
10. Probar escenario de concurrencia con tests transaccionales.

### Bloque I — Testing serio en Django (81–90)

1. Escribir tests de modelos para todas las validaciones críticas.
2. Escribir tests de formularios con casos válidos e inválidos.
3. Escribir tests de vistas para permisos y respuestas HTTP.
4. Escribir tests de integración para flujo: crear alquiler -> pagar -> venta.
5. Crear fixture inicial para pruebas repetibles.
6. Medir cobertura y fijar objetivo mínimo (por ejemplo 70%).
7. Testear consultas optimizadas para evitar N+1 en listados.
8. Testear exportación CSV y su encabezado esperado.
9. Testear comando custom de carga de datos.
10. Crear suite de regresión para bugs reportados por alumnos.

### Bloque J — Gestión, despliegue básico y mantenimiento (91–100)

1. Crear comando `seed_data` con opciones (`--clientes`, `--peliculas`).
2. Crear comando para limpiar alquileres de prueba.
3. Implementar backups SQLite con comando y timestamp.
4. Crear comando para restaurar backup SQLite con confirmación.
5. Configurar logging a archivo rotativo para errores.
6. Separar settings por entorno (`base.py`, `dev.py`, `prod.py`).
7. Agregar chequeos custom en `manage.py check`.
8. Documentar procedimiento de release (paso a paso).
9. Documentar plan de rollback ante error en producción.
10. Preparar checklist final de calidad (tests, migraciones, seguridad, docs).

---

## 13. Problemas frecuentes y cómo interpretarlos

| Síntoma                                      | Causa común                                     | Qué hacer                                        |
| -------------------------------------------- | ----------------------------------------------- | ------------------------------------------------ |
| `No module named django`                     | Venv no activado / paquetes no instalados       | Activar venv y `pip install -r requirements.txt` |
| Error al migrar                              | Modelos cambiaron sin migración                 | `makemigrations` y luego `migrate`               |
| `DisallowedHost`                             | Host no permitido                               | Revisar `ALLOWED_HOSTS` en `settings.py`         |
| Pantalla sin estilo “raro”                   | Normal: el proyecto prioriza simpleza didáctica | Esperado en esta versión                         |
| `TemplateSyntaxError: Invalid filter: soles` | Falta `{% load soles %}`                        | Agregar `load` en la plantilla                   |

---

## 14. Notas para el docente (evaluación sugerida)

Rúbrica simple (10 puntos):

- **3 pts — MVT y flujo:** explica petición→URL→vista→plantilla con un ejemplo real del proyecto.
- **3 pts — Modelo + migraciones:** crea campo nuevo con migración coherente.
- **2 pts — Consultas:** filtra/agrega correctamente con ORM.
- **2 pts — Calidad de entrega:** capturas, instrucciones reproducibles, sin “funciona en mi PC” sin pasos.

---

## 15. Licencia y uso educativo

Proyecto pensado para **uso educativo**. Si se publica, conviene aclarar versión de Python/Django y si `db.sqlite3` se ignora en Git (lo habitual).

---

## 16. Checklist final de calidad (Reto 100 completado)

Antes de dar un bloque por terminado o preparar una entrega, revisar esta lista:

### 16.1. Tests

- [ ] Ejecutar `python manage.py test tienda`.
- [ ] Confirmar que no haya tests rotos por cambios en modelos, formularios o vistas.
- [ ] Si se añadió lógica de negocio nueva, agregar o actualizar tests antes de cerrar la tarea.

### 16.2. Migraciones y base de datos

- [ ] Ejecutar `python manage.py makemigrations --check`.
- [ ] Verificar que toda migración nueva esté versionada en Git.
- [ ] Ejecutar `python manage.py migrate` en entorno local y comprobar que la app levanta sin errores.
- [ ] Revisar que los cambios de esquema no rompan fixtures ni datos de prueba.

### 16.3. Seguridad y configuración

- [ ] Verificar `SECRET_KEY` por variable de entorno en despliegues reales.
- [ ] Revisar `DEBUG=False` fuera de desarrollo.
- [ ] Confirmar `ALLOWED_HOSTS` correcto para el entorno.
- [ ] Validar autenticación y cierre automático de sesión si la funcionalidad tocada afecta seguridad.
- [ ] Comprobar que formularios críticos sigan protegidos por CSRF.

### 16.4. Documentación

- [ ] Actualizar el `README.md` si cambian rutas, comandos, modelos o reglas de negocio.
- [ ] Marcar claramente qué retos ya están hechos, cuáles están parciales y cuáles siguen pendientes.
- [ ] Si se agregó un comando de gestión, documentar su uso con un ejemplo real.
- [ ] Si se agregó una validación importante, explicar dónde ocurre: modelo, formulario, vista o middleware.

### 16.5. Revisión funcional rápida

- [ ] Probar alta, edición y listado de las entidades afectadas.
- [ ] Si hay filtros o búsquedas, confirmar que devuelvan resultados correctos.
- [ ] Si hay cálculos o métricas, revisar al menos un caso manual para validar el resultado.
- [ ] Confirmar que las plantillas carguen sin errores y mantengan navegación básica.

### 16.6. Criterio de salida

Una tarea se considera realmente terminada cuando pasa tests, no deja migraciones pendientes, mantiene seguridad básica, y deja documentación suficiente para que otro alumno o docente pueda reproducir el resultado sin adivinar pasos.

---

## 17. Procedimiento de release paso a paso (Reto 98 completado)

Este proyecto es educativo, pero conviene seguir una secuencia fija antes de publicar cambios para no romper la aplicación.

### 17.1. Preparación local

1. Confirmar qué cambio se va a publicar.
2. Revisar `git status` y asegurarse de no mezclar cambios incompletos.
3. Ejecutar `python manage.py test tienda`.
4. Ejecutar `python manage.py makemigrations --check`.
5. Si hubo cambios de modelos, ejecutar también `python manage.py migrate` en local.

### 17.2. Validación funcional mínima

Antes del release, comprobar al menos:

- Inicio de la app.
- Login y logout.
- Listado de películas.
- Listado de clientes.
- Listado de alquileres.
- Vista de ventas.
- Formularios o vistas nuevas agregadas en el cambio.

### 17.3. Respaldo previo

Si el despliegue usará SQLite:

1. Hacer copia del archivo `db.sqlite3`.
2. Guardar el backup con fecha y hora.
3. Confirmar que el backup pueda restaurarse si algo falla.

### 17.4. Publicación

Secuencia recomendada:

1. Subir o mover el código validado al entorno destino.
2. Configurar variables necesarias del entorno.
3. Ejecutar migraciones pendientes.
4. Reiniciar el proceso o servicio que levanta Django.
5. Abrir la aplicación y validar rutas críticas.

### 17.5. Verificación posterior al release

- Ejecutar `python manage.py check` si aplica en el entorno.
- Revisar que no existan errores inmediatos de plantilla, importaciones o base de datos.
- Probar una operación real de lectura y una de escritura.
- Confirmar que usuarios autenticados puedan entrar y salir correctamente.

### 17.6. Criterio para dar por cerrado el release

Un release se considera correcto cuando:

- Los tests pasaron antes de publicar.
- No quedaron migraciones pendientes.
- La aplicación responde en rutas críticas.
- No hay errores visibles en operaciones básicas.
- Existe un backup previo y un plan claro de rollback.

---

## 18. Plan de rollback ante error en producción (Reto 99 completado)

Si una publicación introduce un error grave, seguir este orden para volver a un estado estable:

### 18.1. Cuándo activar rollback

Aplicar rollback si ocurre alguno de estos casos:

- La aplicación no inicia después del despliegue.
- Fallan rutas críticas como login, alquileres o ventas.
- Una migración deja inconsistente la base de datos.
- Se detecta pérdida de datos, cobros incorrectos o errores repetidos en producción.

### 18.2. Paso 1: detener cambios nuevos

- No seguir cargando datos manualmente hasta entender el problema.
- Si el error afecta ventas o alquileres, avisar al responsable y pausar operaciones sobre el sistema.
- Guardar evidencia mínima: mensaje de error, hora del fallo y acción que lo provocó.

### 18.3. Paso 2: identificar el último estado sano

- Revisar el último commit estable en Git.
- Confirmar qué migraciones estaban aplicadas antes del despliegue fallido.
- Verificar si existe backup reciente de `db.sqlite3`.

### 18.4. Paso 3: volver al código estable

- Regresar al último commit validado del proyecto.
- Levantar el entorno con ese código y verificar que las dependencias no hayan cambiado.
- Si el fallo fue solo de código y no de datos, probar primero el sistema antes de restaurar base de datos.

### 18.5. Paso 4: restaurar base de datos si es necesario

Restaurar `db.sqlite3` solo si hubo corrupción, migraciones defectuosas o datos irrecuperables.

Secuencia recomendada:

1. Detener la aplicación.
2. Hacer una copia de seguridad del archivo roto antes de tocarlo.
3. Restaurar el backup SQLite más reciente y consistente.
4. Ejecutar `python manage.py migrate` solo si el código estable lo necesita.
5. Probar login, listado de películas, clientes, alquileres y ventas.

### 18.6. Paso 5: validación posterior al rollback

- Ejecutar `python manage.py check`.
- Ejecutar `python manage.py test tienda` si el tiempo lo permite antes de reabrir el sistema.
- Confirmar visualmente rutas críticas:
  ` /login/`, `/peliculas/`, `/clientes/`, `/alquileres/`, `/ventas/`.
- Verificar que no haya alquileres creados a medias ni stock negativo inesperado.

### 18.7. Comunicación y cierre

- Registrar qué falló, cuándo falló y qué versión fue revertida.
- Documentar si el problema fue de código, migración, configuración o datos.
- No volver a desplegar hasta que exista una corrección probada en local.

### 18.8. Recomendación práctica para este proyecto

Como este sistema usa SQLite y está pensado para entorno educativo, la medida más segura es mantener copias fechadas de `db.sqlite3` antes de cada cambio importante de modelo o migración. En este contexto, rollback suele significar dos cosas: volver al último commit sano y restaurar el último backup válido de la base de datos si el problema afectó datos.

---

**Token de entrega: F03561FE8009**
