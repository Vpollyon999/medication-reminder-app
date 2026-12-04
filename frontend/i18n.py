"""Patient screen text in English, French and Arabic (the caregiver screens are English only)."""
import re

LANGS = {
    "en": {"label": "English", "short": "EN", "dir": "ltr"},
    "fr": {"label": "Français", "short": "FR", "dir": "ltr"},
    "ar": {"label": "العربية", "short": "ع", "dir": "rtl"},
}

T = {
    "en": {
        "hiMorning": "Good morning, {name}.", "hi": "Hello, {name}.", "at": "At", "today": "Today", "of": "of",
        "tablet": "Tablet", "capsule": "Capsule", "cream": "Cream", "other": "Other", "item": "Item", "task": "Task",
        "done": "Done", "help": "Help", "asked": "Help asked", "youAsked": "You asked for help.",
        "told": "Your contact has been told.", "callContact": "Please call your contact.",
        "again": "Reminder again", "wait": "Wait until", "inMin": "in {n} min", "later": "Later",
        "nothing": "Nothing to do now. Your phone will remind you.",
        "all": "All done. Have a good day, {name}.", "everything": "Everything is marked done.",
        "off": "No connection. Your reminder will come again.", "remind": "Your phone will remind you at the right time.",
        "emptyTitle": "No reminders yet.", "emptyText": "{caregiver} will set up your day.",
        "loading": "Loading…", "retry": "Try again",
        "contactsTitle": "Your contacts", "noContact": "No contact", "waitingOk": "Waiting for your OK",
        "approve": "Yes, add", "removeC": "Remove", "approvedC": "Approved",
        "write": "Write a message", "placeholder": "Type here", "send": "Send", "signOut": "Sign out",
        "rHelp": "I am telling your contact now.", "rMedical": "I cannot advise on medicine. Tap Help.",
        "rDone": "Good. Please tap Done.", "rOther": "Tap Done when finished, or Help.",
    },
    "fr": {
        "hiMorning": "Bonjour, {name}.", "hi": "Bonjour, {name}.", "at": "À", "today": "Aujourd’hui", "of": "sur",
        "tablet": "Comprimé", "capsule": "Gélule", "cream": "Crème", "other": "Autre", "item": "Objet", "task": "Tâche",
        "done": "Fait", "help": "Aide", "asked": "Aide demandée", "youAsked": "Vous avez demandé de l’aide.",
        "told": "Votre contact a été prévenu.", "callContact": "Appelez votre contact, s’il vous plaît.",
        "again": "Rappel", "wait": "Attendez jusqu’à", "inMin": "dans {n} min", "later": "Plus tard",
        "nothing": "Rien à faire. Votre téléphone vous rappellera.",
        "all": "Tout est fait. Bonne journée, {name}.", "everything": "Tout est marqué comme fait.",
        "off": "Pas de connexion. Votre rappel reviendra.", "remind": "Votre téléphone vous rappellera à l’heure.",
        "emptyTitle": "Aucun rappel pour l’instant.", "emptyText": "{caregiver} préparera votre journée.",
        "loading": "Chargement…", "retry": "Réessayer",
        "contactsTitle": "Vos contacts", "noContact": "Aucun contact", "waitingOk": "En attente de votre accord",
        "approve": "Oui, ajouter", "removeC": "Retirer", "approvedC": "Approuvé",
        "write": "Écrire un message", "placeholder": "Écrivez ici", "send": "Envoyer", "signOut": "Se déconnecter",
        "rHelp": "Je préviens votre contact maintenant.",
        "rMedical": "Je ne peux pas conseiller sur les médicaments. Appuyez sur Aide.",
        "rDone": "Bien. Appuyez sur Fait.", "rOther": "Appuyez sur Fait quand c’est fini, ou sur Aide.",
    },
    "ar": {
        "hiMorning": "صباح الخير يا {name}.", "hi": "مرحبا يا {name}.", "at": "عند", "today": "اليوم", "of": "من",
        "tablet": "قرص", "capsule": "كبسولة", "cream": "كريم", "other": "أخرى", "item": "غرض", "task": "مهمة",
        "done": "تم", "help": "مساعدة", "asked": "تم طلب المساعدة", "youAsked": "طلبتِ المساعدة.",
        "told": "تم إخبار الشخص المقرّب منك.", "callContact": "من فضلك اتصلي بالشخص المقرّب منك.",
        "again": "تذكير مرة أخرى", "wait": "انتظري حتى", "inMin": "بعد {n} دقيقة", "later": "لاحقًا",
        "nothing": "لا شيء الآن. هاتفك سيذكّرك.",
        "all": "تم كل شيء. يوم سعيد يا {name}.", "everything": "تم تسجيل كل شيء.",
        "off": "لا يوجد اتصال. سيعود التذكير.", "remind": "هاتفك سيذكّرك في الوقت المناسب.",
        "emptyTitle": "لا توجد تذكيرات بعد.", "emptyText": "{caregiver} سيُعدّ يومك.",
        "loading": "جارٍ التحميل…", "retry": "حاولي مرة أخرى",
        "contactsTitle": "الأشخاص المقرّبون", "noContact": "لا أحد", "waitingOk": "في انتظار موافقتك",
        "approve": "نعم، أضيفيه", "removeC": "إزالة", "approvedC": "تمت الموافقة",
        "write": "اكتبي رسالة", "placeholder": "اكتبي هنا", "send": "إرسال", "signOut": "تسجيل الخروج",
        "rHelp": "أنا أخبر الشخص المقرّب منك الآن.", "rMedical": "لا أستطيع نصحك بشأن الدواء. اضغطي على مساعدة.",
        "rDone": "جيد. اضغطي على تم.", "rOther": "اضغطي على تم عند الانتهاء، أو على مساعدة.",
    },
}

KEYS = list(T["en"])


def t(lang: str, key: str, **variables) -> str:
    text = T.get(lang, {}).get(key) or T["en"].get(key) or key
    return re.sub(r"\{(\w+)\}", lambda m: str(variables.get(m.group(1), "")), text)


def has_key(lang: str, key: str) -> bool:
    return key in T.get(lang, {})
