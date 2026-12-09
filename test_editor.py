"""Pruebas: python test_editor.py"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageCms, ExifTags

import metadata
from editor import Editor, copiar_campo


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def imagen(self, nombre, color="red", tam=(8, 8), **opciones):
        ruta = os.path.join(self.tmp, nombre)
        Image.new("RGB", tam, color).save(ruta, **opciones)
        return ruta


class EditorPNG(Base):
    def test_anadir_leer_y_borrar_campos_de_texto(self):
        png = self.imagen("a.png")
        ed = Editor(png)
        ed.poner("Comment", "hola")
        ed.poner("Autor", "Sergio")
        ed.guardar(png)
        self.assertEqual(Editor(png).campos(), {"Comment": "hola", "Autor": "Sergio"})
        ed = Editor(png)
        ed.borrar("Autor")
        ed.guardar(png)
        self.assertEqual(Editor(png).campos(), {"Comment": "hola"})

    def test_en_png_vale_cualquier_nombre_y_texto_unicode(self):
        png = self.imagen("a.png")
        ed = Editor(png)
        ed.poner("Descripción", "Atardecer en Valladolid ☀")
        ed.guardar(png)
        self.assertEqual(Editor(png).campos()["Descripción"], "Atardecer en Valladolid ☀")

    def test_borrar_un_campo_que_no_existe_avisa(self):
        with self.assertRaises(KeyError):
            Editor(self.imagen("a.png")).borrar("NoExiste")

    def test_guardar_no_cambia_los_pixeles(self):
        png = self.imagen("a.png", color=(12, 34, 56))
        ed = Editor(png)
        ed.poner("Comment", "x")
        ed.guardar(png)
        with Image.open(png) as img:
            self.assertEqual(img.getpixel((3, 3)), (12, 34, 56))

    def test_conserva_el_perfil_de_color(self):
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        png = self.imagen("a.png", icc_profile=icc)
        ed = Editor(png)
        ed.poner("Comment", "x")
        ed.guardar(png)
        with Image.open(png) as img:
            self.assertEqual(img.info.get("icc_profile"), icc)

    def test_se_puede_sobrescribir_el_archivo_abierto(self):
        png = self.imagen("a.png")
        ed = Editor(png)  # lee a memoria, no deja el archivo bloqueado
        ed.poner("Comment", "x")
        ed.guardar(png)
        os.remove(png)
        self.assertFalse(os.path.exists(png))


class EditorJPEG(Base):
    def test_etiquetas_exif(self):
        jpg = self.imagen("a.jpg")
        ed = Editor(jpg)
        ed.poner("Artist", "Sergio")
        ed.poner("Copyright", "2026")
        ed.guardar(jpg)
        self.assertEqual(Editor(jpg).campos(), {"Artist": "Sergio", "Copyright": "2026"})
        ed = Editor(jpg)
        ed.borrar("Artist")
        ed.guardar(jpg)
        self.assertEqual(Editor(jpg).campos(), {"Copyright": "2026"})

    def test_una_etiqueta_que_no_es_exif_se_rechaza_con_ejemplos(self):
        with self.assertRaisesRegex(KeyError, "Artist, Copyright"):
            Editor(self.imagen("a.jpg")).poner("NoExiste", "x")

    def test_comment_va_en_el_marcador_com(self):
        jpg = self.imagen("a.jpg")
        ed = Editor(jpg)
        ed.poner("Comment", "ci1:abc")
        ed.guardar(jpg)
        with Image.open(jpg) as img:
            self.assertEqual(img.info.get("comment"), b"ci1:abc")
            self.assertNotIn(ExifTags.Base.UserComment, img.getexif())
        self.assertEqual(Editor(jpg).campos()["Comment"], "ci1:abc")
        ed = Editor(jpg)
        ed.borrar("Comment")
        ed.guardar(jpg)
        self.assertNotIn("Comment", Editor(jpg).campos())

    def test_un_comentario_con_bytes_invalidos_no_rompe(self):
        jpg = self.imagen("a.jpg", comment=b"caf\xe9")
        self.assertEqual(Editor(jpg).campos()["Comment"], "caf�")

    def test_recomprimir_conserva_las_tablas_de_calidad(self):
        jpg = self.imagen("a.jpg", tam=(32, 32), quality=40)
        with Image.open(jpg) as img:
            antes = img.quantization
        ed = Editor(jpg)
        ed.poner("Artist", "x")
        ed.guardar(jpg)
        with Image.open(jpg) as img:
            self.assertEqual(img.quantization, antes)


class EditorOtros(Base):
    def test_webp_y_tiff_usan_exif(self):
        for nombre in ("a.webp", "a.tiff"):
            with self.subTest(nombre):
                ruta = self.imagen(nombre)
                ed = Editor(ruta)
                ed.poner("ImageDescription", "prueba")
                ed.guardar(ruta)
                self.assertEqual(Editor(ruta).campos().get("ImageDescription"), "prueba")

    def test_webp_no_admite_comment(self):
        with self.assertRaises(KeyError):
            Editor(self.imagen("a.webp")).poner("Comment", "x")


class CopiaEnLote(Base):
    def test_crea_copias_editadas_sin_tocar_los_originales(self):
        png = self.imagen("a.png")
        jpg = self.imagen("a.jpg")
        webp = self.imagen("a.webp")
        ok, errores = copiar_campo("Comment", "ci1:xyz", [png, jpg, webp], sobrescribir=False)
        self.assertEqual(ok, 2)
        self.assertEqual(len(errores), 1)
        self.assertTrue(errores[0].startswith("a.webp: "))
        self.assertEqual(Editor(os.path.join(self.tmp, "a_editado.png")).campos()["Comment"], "ci1:xyz")
        self.assertEqual(Editor(os.path.join(self.tmp, "a_editado.jpg")).campos()["Comment"], "ci1:xyz")
        self.assertEqual(Editor(png).campos(), {})
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "a_editado.webp")))

    def test_sobrescribir_edita_el_original(self):
        png = self.imagen("a.png")
        self.assertEqual(copiar_campo("Comment", "x", [png], sobrescribir=True), (1, []))
        self.assertEqual(Editor(png).campos()["Comment"], "x")

    def test_archivos_que_no_son_imagen_o_no_existen_se_listan_como_error(self):
        falso = os.path.join(self.tmp, "falso.png")
        with open(falso, "w") as f:
            f.write("no soy una imagen")
        ok, errores = copiar_campo("Comment", "x", [falso, os.path.join(self.tmp, "nada.png")], sobrescribir=True)
        self.assertEqual(ok, 0)
        self.assertEqual([e.split(":")[0] for e in errores], ["falso.png", "nada.png"])


class LeerMetadatos(Base):
    def test_info_basica(self):
        datos = metadata.leer_metadatos(self.imagen("a.jpg", tam=(20, 10)))
        self.assertEqual((datos["Formato"], datos["Modo"], datos["Tamano"]), ("JPEG", "RGB", "20x10"))

    def test_exif_gps_y_perfil_resumido(self):
        img = Image.new("RGB", (4, 4))
        exif = img.getexif()
        exif[ExifTags.Base.Artist] = "Sergio"
        exif.get_ifd(ExifTags.IFD.Exif)[ExifTags.Base.DateTimeOriginal] = "2026:01:02 10:00:00"
        exif.get_ifd(ExifTags.IFD.GPSInfo)[ExifTags.GPS.GPSLatitudeRef] = "N"
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        ruta = os.path.join(self.tmp, "a.jpg")
        img.save(ruta, exif=exif, icc_profile=icc)
        datos = metadata.leer_metadatos(ruta)
        self.assertEqual(datos["EXIF.Artist"], "Sergio")
        self.assertEqual(datos["EXIF.DateTimeOriginal"], "2026:01:02 10:00:00")
        self.assertEqual(datos["GPS.GPSLatitudeRef"], "N")
        self.assertEqual(datos["Info.icc_profile"], f"<{len(icc)} bytes>")
        self.assertRegex(datos["Info.exif"], r"^<\d+ bytes>$")

    def test_png_texto_y_chunks(self):
        png = self.imagen("a.png")
        ed = Editor(png)
        ed.poner("Comment", "hola")
        ed.guardar(png)
        datos = metadata.leer_metadatos(png)
        self.assertEqual(datos["Info.Comment"], "hola")
        self.assertTrue(datos["PNG.chunks"].startswith("IHDR (13 B)"))
        self.assertIn("tEXt (12 B)", datos["PNG.chunks"])
        self.assertTrue(datos["PNG.chunks"].endswith("IEND (0 B)"))


def chunk(tipo, datos=b""):
    return len(datos).to_bytes(4, "big") + tipo + datos + b"\0\0\0\0"


class ChunksPNG(Base):
    def escribir(self, contenido):
        ruta = os.path.join(self.tmp, "c.png")
        with open(ruta, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + contenido)
        return ruta

    def test_agrupa_chunks_seguidos_del_mismo_tipo(self):
        ruta = self.escribir(chunk(b"IHDR", b"x" * 13) + chunk(b"IDAT", b"a" * 5) + chunk(b"IDAT", b"b" * 7) + chunk(b"IEND"))
        self.assertEqual(metadata.chunks_png(ruta), "IHDR (13 B), IDATx2 (12 B), IEND (0 B)")

    def test_muestra_chunks_que_pillow_ignora(self):
        ruta = self.escribir(chunk(b"IHDR", b"x" * 13) + chunk(b"caBX", b"c2pa") + chunk(b"IEND"))
        self.assertIn("caBX (4 B)", metadata.chunks_png(ruta))

    def test_avisa_de_datos_escondidos_tras_iend(self):
        ruta = self.escribir(chunk(b"IHDR", b"x" * 13) + chunk(b"IEND") + b"oculto")
        self.assertTrue(metadata.chunks_png(ruta).endswith("datos tras IEND: 6 B"))


class LineaDeComandos(Base):
    def ejecutar(self, *args):
        salida = io.StringIO()
        with mock.patch.object(sys, "argv", ["metadata.py", *args]), contextlib.redirect_stdout(salida):
            metadata.main()
        return salida.getvalue()

    def test_sin_argumentos_muestra_el_uso(self):
        with mock.patch.object(sys, "argv", ["metadata.py"]):
            with self.assertRaises(SystemExit) as ctx:
                metadata.main()
        self.assertIn("Uso:", str(ctx.exception.code))

    def test_varias_imagenes_y_errores_sin_parar(self):
        png = self.imagen("a.png")
        out = self.ejecutar(os.path.join(self.tmp, "nada.png"), png)
        self.assertIn("nada.png ==\n  Error:", out)
        self.assertIn("  Formato: PNG", out)

    def test_los_bytes_se_muestran_como_texto_recortado(self):
        jpg = self.imagen("a.jpg", comment=b"x" * 200)
        linea = next(l for l in self.ejecutar(jpg).splitlines() if l.startswith("  Info.comment:"))
        self.assertEqual(linea, "  Info.comment: " + "x" * 80)


if __name__ == "__main__":
    unittest.main(verbosity=2)
