from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
import uuid
from users.models import User
from django.core.files.base import ContentFile
import io

class Category(models.Model):
    name = models.CharField(max_length=255, verbose_name="Kategoriya nomi")
    description = models.TextField(blank=True, verbose_name="Tavsif")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Kategoriya"
        verbose_name_plural = "Kategoriyalar"
        ordering = ['name']

    def __str__(self):
        return self.name


def product_image_path(instance, filename):
    ext = filename.rsplit('.', 1)[-1].lower()
    return f"products/{uuid.uuid4().hex[:8]}.{ext}"


class Product(models.Model):
    name = models.CharField(max_length=255, verbose_name="Mahsulot nomi")
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='products', verbose_name="Kategoriya")
    cost_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Kelgan narxi")
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Sotish narxi")
    stock = models.IntegerField(default=0, verbose_name="Ombordagi miqdor")
    UNIT_CHOICES = [
        ('dona', 'Dona'),
        ('kg', 'Kilogram'),
        ('g', 'Gram'),
        ('litr', 'Litr'),
        ('ml', 'Millilitr'),
        ('metr', 'Metr'),
        ('sm', 'Santimetr'),
        ('quti', 'Quti'),
        ('juft', 'Juft'),
        ('paket', 'Paket'),
    ]
    unit = models.CharField(
        max_length=10, choices=UNIT_CHOICES, default='dona',
        verbose_name="O'lchov birligi"
    )
    barcode = models.CharField(max_length=100, blank=True, unique=True, null=True)
    image = models.ImageField(upload_to=product_image_path, blank=True, null=True, verbose_name="Rasm")
    is_active = models.BooleanField(default=True, verbose_name="Faol")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    IMAGE_MAX_WIDTH = 400
    IMAGE_MAX_HEIGHT = 400
    IMAGE_QUALITY = 82
    IMAGE_MAX_KB = 150

    class Meta:
        verbose_name = "Mahsulot"
        verbose_name_plural = "Mahsulotlar"
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Eski rasmni tracking qilish
        old_image = None
        if self.pk:
            try:
                old_image = Product.objects.get(pk=self.pk).image
            except Product.DoesNotExist:
                pass

        super().save(*args, **kwargs)

        # Rasm yangi yuklangan bo'lsa compress qil
        if self.image and (not old_image or self.image != old_image):
            self._compress_image()

    def _compress_image(self):
        """
        Pillow orqali rasm optimizatsiyasi:
         - Max 400x400 px (nisbat saqlanadi)
         - WEBP formatiga o'girish
         - Sifat 82 (ko'rinish zo'r, hajm kichik)
         - 150KB dan kichik bo'lsa o'zgartirmaymiz
        """
        try:
            from PIL import Image as PilImage, ImageOps

            self.image.open()
            raw = self.image.read()
            self.image.close()

            if len(raw) <= self.IMAGE_MAX_KB * 1024:
                return

            img = PilImage.open(io.BytesIO(raw))

            # Telefon rasmlari uchun EXIF rotation fix
            try:
                img = ImageOps.exif_transpose(img)
            except Exception:
                pass

            # RGB ga o'girish
            if img.mode in ('RGBA', 'LA'):
                bg = PilImage.new('RGB', img.size, (255, 255, 255))
                bg.paste(img, mask=img.split()[-1])
                img = bg
            elif img.mode == 'P':
                img = img.convert('RGBA')
                bg = PilImage.new('RGB', img.size, (255, 255, 255))
                bg.paste(img, mask=img.split()[-1])
                img = bg
            elif img.mode != 'RGB':
                img = img.convert('RGB')

            # O'lchamni kamaytirish
            img.thumbnail(
                (self.IMAGE_MAX_WIDTH, self.IMAGE_MAX_HEIGHT),
                PilImage.LANCZOS,
            )

            # WEBP saqlash
            output = io.BytesIO()
            img.save(output, format='WEBP', quality=self.IMAGE_QUALITY, method=6)
            output.seek(0)

            # Eski faylni o'chirish
            old_name = self.image.name
            storage = self.image.storage
            if storage.exists(old_name):
                storage.delete(old_name)

            # Yangi .webp fayl nomi
            base = old_name.rsplit('.', 1)[0]
            new_name = f"{base}.webp"

            self.image.save(new_name, ContentFile(output.read()), save=False)
            Product.objects.filter(pk=self.pk).update(image=self.image.name)

        except ImportError:
            pass  # Pillow yo'q
        except Exception:
            pass  # Buzilgan rasm — o'tkazib yuborish

    @property
    def image_url(self):
        if self.image:
            try:
                return self.image.url
            except Exception:
                return None
        return None

    @property
    def profit_margin(self):
        if self.cost_price > 0:
            return ((self.sale_price - self.cost_price) / self.cost_price) * 100
        return 0

    @property
    def profit_per_item(self):
        return self.sale_price - self.cost_price

    @property
    def is_low_stock(self):
        return self.stock < 5



class Sale(models.Model):
    PAYMENT_CHOICES = [
        ('cash', 'Naqd'),
        ('card', 'Karta'),
        ('transfer', "O'tkazma"),
    ]
    STATUS_CHOICES = [
        ('completed', 'Tugallangan'),
        ('cancelled', 'Bekor qilingan'),
        ('refunded', 'Qaytarilgan'),
    ]

    receipt_number = models.CharField(max_length=20, unique=True, blank=True)
    seller = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='sales', verbose_name="Sotuvchi")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default='cash', verbose_name="To'lov turi")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='completed', verbose_name="Holat")
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Chegirma")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="Jami summa")
    notes = models.TextField(blank=True, verbose_name="Izoh")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Sotuv"
        verbose_name_plural = "Sotuvlar"
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = f"REC-{timezone.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"#{self.receipt_number} - {self.total_amount:,.0f} so'm"

    def calculate_total(self):
        total = sum(item.subtotal for item in self.items.all())
        self.total_amount = total - self.discount
        self.save()
        return self.total_amount

    @property
    def total_profit(self):
        return sum(item.profit for item in self.items.all())


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='items', verbose_name="Sotuv")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='sale_items', verbose_name="Mahsulot")
    quantity = models.IntegerField(default=1, verbose_name="Miqdor")
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Birlik narxi")
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="Birlik tannarxi")

    class Meta:
        verbose_name = "Sotuv elementi"
        verbose_name_plural = "Sotuv elementlari"

    def __str__(self):
        return f"{self.product.name} x{self.quantity}"

    @property
    def subtotal(self):
        return self.unit_price * self.quantity

    @property
    def profit(self):
        return (self.unit_price - self.unit_cost) * self.quantity


class StockMovement(models.Model):
    MOVEMENT_TYPES = [
        ('in', 'Kirim'),
        ('out', 'Chiqim'),
        ('adjustment', 'Tuzatish'),
    ]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='movements')
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    quantity = models.IntegerField()
    reason = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.product.name} {self.movement_type} {self.quantity}"


class Customer(models.Model):
    name = models.CharField(max_length=255, verbose_name="Mijoz ismi")
    phone = models.CharField(max_length=50, unique=True, verbose_name="Telefon raqami")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Mijoz"
        verbose_name_plural = "Mijozlar"
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.phone})"


class Debt(models.Model):
    STATUS_CHOICES = [
        ('active', 'Aktiv'),
        ('paid', 'Yopilgan'),
        ('overdue', 'Kechiktirilgan'),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='debts',
        verbose_name="Mijoz",
    )
    sale = models.ForeignKey(
        Sale,
        on_delete=models.CASCADE,
        related_name='debts',
        verbose_name="Chek",
    )
    customer_name = models.CharField(max_length=255, verbose_name="Mijoz ismi")
    customer_phone = models.CharField(max_length=50, verbose_name="Telefon raqami")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Jami summa")
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="To'langan summa")
    remaining_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Qolgan qarz")
    due_date = models.DateField(verbose_name="Qarz muddati")
    is_paid = models.BooleanField(default=False, verbose_name="To'langan")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='active',
        verbose_name="Holat",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Qarz"
        verbose_name_plural = "Qarzlar"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.customer_name} - {self.remaining_amount:,.0f} so'm"