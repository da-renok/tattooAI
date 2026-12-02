import sys
from pathlib import Path

from django.contrib.auth.hashers import make_password
from django.core.files import File
from django.core.files.storage import default_storage
from django.db import migrations

SEED_DIR = Path(__file__).resolve().parent.parent / "seed_data" / "masters"
PASSWORD = "Str0ng-pass-123"

STYLES = [
    ("realism", "Realism", "Фотореалістичні портрети та анімалістика, зазвичай у чорно-сірій гамі."),
    ("fine-line", "Fine Line", "Надтонкі лінії, мінімалістичні та делікатні сюжети."),
    ("botanical", "Botanical", "Квіти, рослини та флористичні мотиви."),
    ("old-school", "Old School", "Класична американська школа: чіткі контури й насичені кольори."),
    ("neo-traditional", "Neo-Traditional", "Сучасне прочитання олдскулу з ілюстративною подачею та деталізацією."),
    ("graphic", "Graphic", "Контрастна чорно-біла графіка, геометрія та орнаменти."),
    ("dotwork", "Dotwork", "Тінювання щільними точками, мандали та геометричні візерунки."),
]

MASTERS = [
    {
        "username": "mark_kovalenko",
        "first_name": "Марк",
        "last_name": "Коваленко",
        "experience_years": 7,
        "styles": ["realism"],
        "bio": (
            "Спеціалізується на фотореалістичних портретах, скульптурних композиціях "
            "та анімалістиці у чорно-сірій гамі. Марк приділяє максимальну увагу грі "
            "світла й тіні, мікродеталям та плавним переходам, щоб татуювання виглядало "
            "об'ємним і живим. Допомагає адаптувати складні референси під анатомію тіла."
        ),
        "works": [
            ("1.jpg", "realism", "Черепи на всю спину", "Масштабна чорно-сіра композиція з черепами на всю спину."),
            ("2.jpg", "realism", "Жіночий портрет", "Реалістичний жіночий портрет із сюрреалістичними елементами на передпліччі."),
            ("3.jpg", "realism", "Лев", "Фотореалістичний портрет лева з детальною проробкою шерсті та погляду."),
        ],
    },
    {
        "username": "alina_melnyk",
        "first_name": "Аліна",
        "last_name": "Мельник",
        "experience_years": 4,
        "styles": ["fine-line", "botanical"],
        "bio": (
            "Працює з надтонкими лініями, витонченими флористичними мотивами та "
            "мінімалістичними сюжетами. Роботи Аліни відрізняються легкістю, акуратними "
            "контурами та делікатним штрихуванням віпшейдингом. Ідеальний вибір для тих, "
            "хто шукає ніжне, стримане та естетичне перше татуювання."
        ),
        "works": [
            ("1.jpg", "fine-line", "Ірис на ребрах", "Витончений ірис тонкими лініями вздовж ребер."),
            ("2.jpg", "fine-line", "Гілочка на ключиці", "Мініатюрна кольорова гілочка з квітами на ключиці."),
            ("3.jpg", "botanical", "Квіти на передпліччі", "Ботанічна композиція з квітами та легким віпшейдингом."),
        ],
    },
    {
        "username": "taras_bondarenko",
        "first_name": "Тарас",
        "last_name": "Бондаренко",
        "experience_years": 9,
        "styles": ["old-school", "neo-traditional"],
        "bio": (
            "Поєднує класичну американську школу з насиченими кольорами, чіткими "
            "контурами та сучасною ілюстративною подачею. Створює яскраві авторські "
            "ескізи з міфічними істотами, кинджалами, трояндами та персонажами. Його "
            "татуювання зберігають контрастність і читабельність навіть через багато років."
        ),
        "works": [
            ("1.jpg", "old-school", "Пантера у вогні", "Класична пантера в полум'ї з насиченими кольорами на стегні."),
            ("2.jpg", "neo-traditional", "Маска Калі", "Неотрадишнл-портрет богині Калі на передпліччі."),
            ("3.jpg", "neo-traditional", "Ліхтар", "Яскравий орнаментальний ліхтар у неотрадишнл-стилі на руці."),
        ],
    },
    {
        "username": "sofia_savchenko",
        "first_name": "Софія",
        "last_name": "Савченко",
        "experience_years": 5,
        "styles": ["graphic", "dotwork"],
        "bio": (
            "Створює концептуальні чорно-білі роботи, побудовані на контрасті чіткої "
            "графіки, геометричних форм та щільного точкового тінювання (дотворку). "
            "Софія любить працювати з абстракцією, орнаментами та сюрреалістичними "
            "образами, розробляючи індивідуальні ескізи під конкретну ділянку тіла."
        ),
        "works": [
            ("1.jpg", "dotwork", "Дотворк-рукав", "Повний рукав із геометрією та точковим тінюванням."),
            ("2.jpg", "graphic", "Орнамент", "Графічний хвилястий орнамент на руці."),
            ("3.jpg", "dotwork", "Геометрична зірка", "Мандала-зірка на плечі з дотворк-заливкою."),
            ("4.jpg", "graphic", "Око в мандалі", "Графічна композиція з оком і мандалою."),
        ],
    },
]


def is_test_run():
    return len(sys.argv) > 1 and sys.argv[1] == "test"


def store(src, name):
    if not default_storage.exists(name):
        with src.open("rb") as fh:
            name = default_storage.save(name, File(fh))
    return name


def seed(apps, schema_editor):
    if is_test_run():
        return

    User = apps.get_model("users", "User")
    Style = apps.get_model("tattoos", "Style")
    ArtistProfile = apps.get_model("tattoos", "ArtistProfile")
    PortfolioWork = apps.get_model("tattoos", "PortfolioWork")

    styles = {}
    for slug, name, description in STYLES:
        styles[slug], _ = Style.objects.get_or_create(
            slug=slug, defaults={"name": name, "description": description}
        )

    for master in MASTERS:
        username = master["username"]
        if User.objects.filter(username=username).exists():
            continue

        folder = username.replace("_", "-")
        user = User.objects.create(
            username=username,
            email=f"{username}@example.com",
            password=make_password(PASSWORD),
            first_name=master["first_name"],
            last_name=master["last_name"],
            role="artist",
        )
        profile = ArtistProfile.objects.create(
            user=user,
            display_name=f'{master["first_name"]} {master["last_name"]}',
            bio=master["bio"],
            photo=store(SEED_DIR / folder / "avatar.jpg", f"artists/seed/{folder}.jpg"),
            experience_years=master["experience_years"],
        )
        profile.styles.set([styles[s] for s in master["styles"]])

        for filename, style_slug, title, description in master["works"]:
            PortfolioWork.objects.create(
                artist=profile,
                style=styles[style_slug],
                title=title,
                description=description,
                image=store(
                    SEED_DIR / folder / filename,
                    f"portfolio/seed/{folder}-{filename}",
                ),
            )


def unseed(apps, schema_editor):
    User = apps.get_model("users", "User")
    Style = apps.get_model("tattoos", "Style")
    ArtistProfile = apps.get_model("tattoos", "ArtistProfile")
    PortfolioWork = apps.get_model("tattoos", "PortfolioWork")

    usernames = [m["username"] for m in MASTERS]
    files = list(
        PortfolioWork.objects.filter(artist__user__username__in=usernames)
        .values_list("image", flat=True)
    ) + list(
        ArtistProfile.objects.filter(user__username__in=usernames)
        .values_list("photo", flat=True)
    )
    for name in files:
        if name and default_storage.exists(name):
            default_storage.delete(name)
    User.objects.filter(username__in=usernames).delete()

    Style.objects.filter(
        slug__in=[slug for slug, _, _ in STYLES],
        artists__isnull=True,
        works__isnull=True,
        sketches__isnull=True,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("tattoos", "0003_alter_tattoorequest_size"),
        ("users", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
