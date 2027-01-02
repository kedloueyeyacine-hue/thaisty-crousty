const $ = i => document.getElementById(i);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const store = { get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch (e) { return d; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} } };
let LANG = store.get('lang', null) || ((navigator.language || '').startsWith('fr') ? 'fr' : 'ar');

// clé : [العربية, français]
const T = {
  login_required:['يجب تسجيل الدخول','Connexion requise'], forbidden:['ليست لديك الصلاحية','Action non autorisée'], not_found:['غير موجود','Introuvable'],
  invalid:['بيانات غير صالحة','Données invalides'], bad_price:['سعر غير صالح','Prix invalide'], bad_gps:['موقع GPS غير صالح','Position GPS invalide'], bad_zone:['منطقة التوصيل غير صالحة: اسم و3 نقاط على الأقل','Zone invalide : un nom et au moins 3 points'],
  location_required:['حدد موقعك أو اختر منطقتك','Indiquez votre position ou votre quartier'], no_delivery:['عذراً، لا توجد خدمة توصيل إلى عنوانك','Désolé, nous ne livrons pas à cette adresse'],
  closed:['المطعم مغلق حالياً','Le restaurant est fermé pour le moment'], bad_contact:['الاسم أو رقم الهاتف غير صحيح','Nom ou téléphone invalide'], empty_cart:['السلة فارغة','Panier vide'],
  address_required:['أدخل عنوانك بالتفصيل','Saisissez votre adresse complète'], branch_changed:['تغيّر الفرع المناسب لعنوانك، أعد تأكيد الموقع','Le restaurant qui dessert votre adresse a changé, confirmez à nouveau'],
  bad_quantity:['كمية غير صالحة','Quantité invalide'], unavailable:['أحد المنتجات لم يعد متوفراً','Un article n’est plus disponible'], price_changed:['تغيّرت الأسعار، راجع سلتك ثم أكد','Les prix ont changé, vérifiez votre panier'],
  too_many:['محاولات كثيرة. انتظر 10 دقائق ثم حاول','Trop d’essais. Patientez 10 minutes'], order_not_found:['لم نجد هذا الطلب','Commande introuvable'], bad_login:['اسم المستخدم أو كلمة السر خطأ','Identifiant ou mot de passe incorrect'],
  too_large:['الملف كبير جداً','Fichier trop volumineux'], bad_image:['صورة JPG أو PNG أو WEBP فقط','Image JPG, PNG ou WEBP requise'], bad_transition:['تغيّرت حالة الطلب، حدّث القائمة','Le statut a déjà changé'],
  reason_required:['اكتب سبب الرفض','Indiquez le motif du refus'], name_price_required:['الاسم والسعر مطلوبان','Nom et prix requis'], name_required:['الاسم مطلوب','Nom requis'], bad_time:['الوقت بصيغة 11:00','Heure au format 11:00'],
  branch_has_orders:['لا يمكن حذف فرع لديه طلبات جارية','Ce restaurant a des commandes en cours'], bad_username:['اسم المستخدم: 3 أحرف لاتينية أو أرقام على الأقل (admin محجوز)','Identifiant : 3 lettres/chiffres minimum (admin réservé)'],
  weak_password:['كلمة السر 8 أحرف على الأقل','Mot de passe : 8 caractères minimum'], username_taken:['اسم المستخدم مستعمل','Identifiant déjà utilisé'], network:['تعذر الاتصال، تحقق من الإنترنت','Connexion impossible'],
  verify_first:['أكّد التحقق من الفرع قبل تفعيله','Vérifiez le restaurant avant de l’activer'],
  from:['ابتداءً من','à partir de'], checkout:['إتمام الطلب','Commander'], price_note:['السعر النهائي حسب الفرع الذي سيجهز طلبك','Le prix final dépend du restaurant qui prépare la commande'],
  not_here:['غير متوفر في هذا الفرع: احذفه للمتابعة','Indisponible dans ce restaurant : retirez-le pour continuer'], your_branch:['فرع طلبك','Votre restaurant'], review:['راجع طلبك','Vérifiez votre commande'],
  pick_near:['اختر الفرع الأقرب إليك','Choisissez le restaurant le plus proche'], shared_dish:['المأكولات موحدة لكل الفروع: المدير وحده يعدلها','Les plats sont communs : seul le directeur les modifie'], dish_exists:['يوجد طبق بهذا الاسم','Un plat porte déjà ce nom'], dish_worker:['المأكولات نفسها في كل الفروع. يمكنك فقط تحديد المتوفر منها في فرعك.','Les plats sont les mêmes partout. Indiquez seulement ceux disponibles ici.'], dish_boss:['أي طبق تضيفه أو تعدله يتغير في كل الفروع.','Un plat ajouté ou modifié l’est dans tous les restaurants.'], no_gps:['أو أكتب عنواني يدوياً','Ou écrire mon adresse'], install:['تحميل التطبيق','Télécharger l’application'], app_box:['تطبيق Thaisty Crousty على هاتفك','Thaisty Crousty sur votre téléphone'], ios_title:['التثبيت على iPhone','Installer sur iPhone'],
  ios1:['افتح هذا الموقع في Safari','Ouvrez ce site dans Safari'], ios2:['المس زر المشاركة (مربع يخرج منه سهم)','Touchez le bouton Partager (carré avec une flèche)'], ios3:['اختر «إضافة إلى الشاشة الرئيسية»','Choisissez « Sur l’écran d’accueil »'], ios4:['المس «إضافة»','Touchez « Ajouter »'],
  admin_hint:['أنت المدير؟ اسم المستخدم هو admin','Directeur ? L’identifiant est admin'], help_link:['كيف أثبّت التطبيق على هاتفي؟','Comment installer l’application ?'], and_title:['التثبيت على Android','Installer sur Android'],
  and1:['افتح هذا الرابط في متصفح Google Chrome، في تبويب عادي وليس خفياً','Ouvrez ce lien dans Google Chrome, dans un onglet normal (pas privé)'], and2:['المس القائمة ⋮ أعلى الشاشة','Touchez le menu ⋮ en haut'], and3:['اختر «تثبيت التطبيق» أو «إضافة إلى الشاشة الرئيسية»','Choisissez « Installer l’application » ou « Ajouter à l’écran d’accueil »'], copy:['نسخ الرابط','Copier le lien'], copied:['تم نسخ الرابط','Lien copié'], worker_hint:['حساب العامل ينشئه المدير أولاً. أنت المدير؟ ادخل باسم admin وكلمة سر المدير، ثم أنشئ الحساب','Le directeur crée d’abord le compte. Vous êtes le directeur ? Entrez avec admin, puis créez le compte'], new_worker:['إنشاء حساب عامل لهذا الفرع','Créer un compte employé pour ce restaurant'], made:['تم. يدخل العامل بهذا الاسم والرمز بعد اختيار هذا الفرع','Compte créé : l’employé entre avec ce nom et ce code après avoir choisi ce restaurant'], show:['إظهار ما أكتبه','Afficher la saisie'], staff_link:['دخول العمال','Espace employés'], pick_branch:['اختر الفرع الذي تعمل فيه','Choisissez votre restaurant'], secret:['الرمز السري','Code secret'], unverified:['غير مؤكد','Non vérifié'], no_location:['الموقع غير محدد','Position non renseignée'], other_branch:['تغيير الفرع','Changer de restaurant'],
  wilaya:['الولاية','Wilaya'], city:['المدينة','Ville'], verified_box:['تحققتُ من العنوان والموقع','J’ai vérifié l’adresse et la position'], active_box:['الفرع مفعّل (يظهر للزبائن)','Restaurant activé (visible par les clients)'], disabled:['معطّل','Désactivé'],
  slogan:['تحبه اليوم وتحبه غداً','Tu aimes aujourd’hui, tu aimeras demain.'], how:['كيف تريد استلام طلبك؟','Comment recevoir votre commande ?'], delivery:['التوصيل إلى المنزل','Livraison à domicile'], pickup:['الاستلام من المطعم','Retrait au restaurant'],
  gps:['تحديد موقعي عبر GPS','Me localiser par GPS'], onmap:['أو المس الخريطة لتحديد مكانك','Ou touchez la carte pour placer votre position'], confirm_loc:['تأكيد الموقع','Confirmer la position'],
  manual:['لا تريد مشاركة موقعك؟ اختر منطقتك','Sans GPS : choisissez votre quartier'], choose_area:['اختر المنطقة…','Choisir le quartier…'], continue:['متابعة','Continuer'], not_listed:['إذا لم تجد منطقتك فلا توجد خدمة توصيل إليها','Si votre quartier n’est pas listé, nous ne le livrons pas'],
  searching:['جارٍ تحديد موقعك…','Recherche de votre position…'], denied:['لم يتم السماح بالموقع. المس الخريطة أو اختر منطقتك.','Position refusée. Touchez la carte ou choisissez votre quartier.'],
  gps_fail:['تعذر تحديد الموقع. تأكد من تشغيل GPS أو اختر منطقتك.','Position introuvable. Activez le GPS ou choisissez votre quartier.'], accuracy:['تم تحديد موقعك (الدقة حوالي {n} م). صححه على الخريطة إن لزم ثم أكده.','Position trouvée (précision ≈ {n} m). Corrigez sur la carte si besoin, puis confirmez.'],
  no_branches:['لا توجد فروع متاحة حالياً','Aucun restaurant disponible pour le moment'], choose:['اختيار','Choisir'], directions:['عرض على الخريطة','Voir sur la carte'], change:['تغيير','Changer'],
  open:['مفتوح','Ouvert'], shut:['مغلق','Fermé'], food:['المأكولات','Les plats'], drinks:['العصائر والمشروبات','Jus et boissons'], empty_section:['لا توجد منتجات هنا بعد','Aucun article pour le moment'],
  add:['أضف إلى السلة','Ajouter'], soldout:['نفدت الكمية','Épuisé'], soon:['السعر قريباً','Prix à venir'], cart:['السلة','Panier'], cart_title:['سلة المشتريات','Votre panier'], remove:['حذف','Retirer'],
  name:['الاسم الكامل','Nom complet'], phone:['رقم الهاتف','Téléphone'], address:['العنوان (الحي، الشارع، العمارة…)','Adresse (rue, bâtiment, étage…)'], note:['ملاحظة (اختياري)','Remarque (facultatif)'],
  total:['المجموع','Total'], fee:['التوصيل','Livraison'], fee_tbc:['+ رسوم التوصيل تُحدد لاحقاً','+ frais de livraison à confirmer'], cash:['الدفع نقداً عند الاستلام','Paiement en espèces à la réception'], order:['تأكيد الطلب','Confirmer la commande'], sending:['جارٍ الإرسال…','Envoi…'],
  clear_cart:['تغيير الفرع سيفرغ السلة. متابعة؟','Changer de restaurant videra le panier. Continuer ?'],
  track:['تتبع طلبي','Suivre ma commande'], code:['رقم الطلب','Numéro de commande'], track_btn:['تتبع','Suivre'], keep_code:['احتفظ برقم طلبك. تتحدث هذه الصفحة تلقائياً.','Gardez ce numéro. Cette page se met à jour toute seule.'],
  s_nouvelle:['تم إرسال الطلب','Commande envoyée'], s_acceptee:['تم قبول الطلب','Commande acceptée'], s_prep:['قيد التحضير','En préparation'], s_ready_pick:['جاهز للاستلام','Prête à retirer'], s_ready_del:['خرج للتوصيل','En cours de livraison'], s_done:['تم التسليم','Remise au client'], s_rejected:['تم رفض الطلب','Commande refusée'],
  reason:['سبب الرفض','Motif du refus'], whatsapp_send:['إرسال أيضاً عبر WhatsApp','Envoyer aussi sur WhatsApp'], close:['إغلاق','Fermer'], back:['رجوع','Retour'], new_order:['طلب جديد','Nouvelle commande'],
  staff_title:['لوحة العامل','Espace employé'], boss_title:['لوحة المدير','Direction'], username:['اسم المستخدم','Identifiant'], password:['كلمة السر','Mot de passe'], signin:['دخول','Se connecter'], logout:['خروج','Déconnexion'],
  alerts:['تفعيل التنبيه الصوتي','Activer le son'], alerts_on:['التنبيه مفعّل، اترك الصفحة مفتوحة','Son activé, gardez la page ouverte'], orders:['الطلبات','Commandes'],
  g_new:['الجديدة','Nouvelles'], g_acc:['المقبولة','Acceptées'], g_prep:['قيد التحضير','En préparation'], g_ready:['الجاهزة','Prêtes'], g_done:['المكتملة','Terminées'], no_orders:['لا توجد طلبات','Aucune commande'],
  accept:['قبول الطلب','Accepter'], start:['بدء التحضير','Préparer'], ready_pick:['جاهز للاستلام','Prête'], ready_del:['خرج للتوصيل','Partie en livraison'], finish:['تم التسليم','Remise'], reject:['رفض','Refuser'], map:['الخريطة','Carte'],
  accepting:['استقبال الطلبات','Commandes ouvertes'], deliv_on:['التوصيل متاح','Livraison active'], new_item:['إضافة منتج','Ajouter un article'], pname:['اسم المنتج','Nom'], price:['السعر','Prix'], desc:['الوصف (اختياري)','Description (facultatif)'],
  photo:['الصورة (من الهاتف)','Photo (depuis le téléphone)'], available:['متوفر','Disponible'], save:['حفظ','Enregistrer'], del:['حذف','Supprimer'], sure:['تأكيد الحذف؟','Confirmer ?'], saved:['تم الحفظ','Enregistré'], new_alert:['طلب جديد','Nouvelle commande'], no_branch:['لا يوجد فرع بعد. أنشئه من لوحة المدير.','Aucun restaurant. Créez-le dans la direction.'],
  overview:['الإحصائيات','Statistiques'], branches:['الفروع','Restaurants'], users:['العمال والصلاحيات','Comptes'], all_orders:['كل الطلبات','Toutes les commandes'], p_today:['اليوم','Aujourd’hui'], p_7:['7 أيام','7 jours'], p_30:['30 يوماً','30 jours'], p_all:['الكل','Tout'],
  revenue:['الإيرادات (الطلبات المسلّمة)','Recettes (commandes remises)'], n_orders:['الطلبات','Commandes'], delivered:['المسلّمة','Remises'], rejected:['المرفوضة','Refusées'], customers:['الزبائن','Clients'], average:['متوسط الطلب','Panier moyen'], all:['كل الفروع','Tous les restaurants'],
  add_branch:['فرع جديد','Nouveau restaurant'], edit:['تعديل','Modifier'], bname:['اسم الفرع','Nom du restaurant'], baddress:['العنوان','Adresse'], wa:['WhatsApp (مع رمز الدولة)','WhatsApp (avec indicatif)'], hours:['معلومات أوقات العمل','Texte des horaires'], open_time:['وقت الفتح','Ouverture'], close_time:['وقت الإغلاق','Fermeture'], dfee:['رسوم التوصيل (فارغ = تُحدد لاحقاً)','Frais de livraison (vide = à confirmer)'],
  bloc:['موقع الفرع: المس الخريطة أو استعمل GPS','Position : touchez la carte ou utilisez le GPS'], zones:['مناطق التوصيل','Zones de livraison'], zname:['اسم المنطقة (يظهر للزبون)','Nom du quartier (visible par le client)'], radius:['نصف القطر (كم)','Rayon (km)'], zcircle:['إنشاء دائرة حول الفرع','Cercle autour du restaurant'], zdraw:['رسم على الخريطة','Dessiner sur la carte'], zfinish:['إنهاء الرسم','Terminer le tracé'], zhelp:['المس حدود المنطقة نقطة بعد نقطة ثم اضغط «إنهاء الرسم»','Touchez les coins de la zone puis « Terminer le tracé »'],
  need_loc:['حدد موقع الفرع أولاً','Placez d’abord le restaurant'], no_zone:['لا توجد مناطق: لن يستقبل هذا الفرع طلبات توصيل','Aucune zone : ce restaurant ne recevra pas de livraisons'], del_branch:['حذف الفرع','Supprimer le restaurant'],
  add_user:['حساب جديد','Nouveau compte'], role:['الصلاحية','Rôle'], worker:['عامل','Employé'], manager:['مدير','Directeur'], branch:['الفرع','Restaurant'], p_products:['إدارة المنتجات','Gère les articles'], p_orders:['إدارة الطلبات','Gère les commandes'], active:['الحساب مفعّل','Compte actif'], newpass:['كلمة سر جديدة (اتركها فارغة للإبقاء)','Nouveau mot de passe (vide = inchangé)'], manage_products:['إدارة المنتجات ولوحة الفرع','Articles et tableau du restaurant']
};
const t = (k, v) => { let s = T[k] ? T[k][LANG === 'ar' ? 0 : 1] : k; if (v !== undefined) s = s.replace('{n}', v); return s; };
const money = (c, cur) => '\u2066' + (c / 100).toLocaleString('fr-FR') + ' ' + String(cur || 'DA').replace(/[<>&"']/g, '') + '\u2069';
const when = s => new Date(s.replace(' ', 'T') + 'Z').toLocaleString(LANG === 'ar' ? 'ar-DZ' : 'fr-FR', { dateStyle: 'short', timeStyle: 'short' });
const mapsLink = (lat, lng) => `https://maps.google.com/?q=${encodeURIComponent(lat + ',' + lng)}`;

async function api(url, data, file) {
  let r, j;
  try {
    r = await fetch(url, data === undefined ? {} : { method: 'POST', headers: { 'Content-Type': file ? data.type : 'application/json' }, body: file ? data : JSON.stringify(data) });
    j = await r.json();
  } catch (e) { throw Object.assign(Error(t('network')), { code: 'network' }); }
  if (!r.ok) throw Object.assign(Error(t(j.error)), { code: j.error, status: r.status });
  return j;
}
let toastTimer;
function toast(m) { let el = $('toast'); if (!el) { el = document.createElement('div'); el.id = 'toast'; el.className = 'toast'; el.setAttribute('role', 'status'); } (document.querySelector('dialog[open]') || document.body).append(el); el.textContent = m; el.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => el.hidden = true, 3500); }

function applyLang() {
  document.documentElement.lang = LANG; document.documentElement.dir = LANG === 'ar' ? 'rtl' : 'ltr';
  for (const el of document.querySelectorAll('[data-t]')) el.textContent = t(el.dataset.t);
  for (const el of document.querySelectorAll('[data-ph]')) { el.placeholder = t(el.dataset.ph); el.setAttribute('aria-label', t(el.dataset.ph)); }
  const b = $('lang'); if (b) b.textContent = LANG === 'ar' ? 'Français' : 'العربية';
}
function initLang(redraw) { applyLang(); if ($('lang')) $('lang').onclick = () => { LANG = LANG === 'ar' ? 'fr' : 'ar'; store.set('lang', LANG); applyLang(); redraw(); }; }

// ---------- cartes de commande (employé et direction) ----------
const STATUS_KEY = { 'nouvelle': 's_nouvelle', 'acceptée': 's_acceptee', 'en préparation': 's_prep', 'terminée': 's_done', 'annulée': 's_rejected' };
const statusText = (status, mode) => t(status === 'prête' ? (mode === 'livraison' ? 's_ready_del' : 's_ready_pick') : STATUS_KEY[status]);
function orderCard(o, branchName) {
  const next = { 'nouvelle': ['acceptée', 'accept'], 'acceptée': ['en préparation', 'start'], 'en préparation': ['prête', o.mode === 'livraison' ? 'ready_del' : 'ready_pick'], 'prête': ['terminée', 'finish'] }[o.status];
  const [lat, lng] = (o.gps || '').split(',');
  return `<div class="card" data-order="${o.id}"><div class="row"><b><bdi>#${esc(o.code || o.id)}</bdi> · ${money(o.total, o.currency)}</b><span class="badge">${statusText(o.status, o.mode)}</span></div>
  <div class="muted">${when(o.created)} · ${t(o.mode === 'livraison' ? 'delivery' : 'pickup')}${branchName ? ' · ' + esc(branchName) : ''}</div>
  <div>${esc(o.name)} · <a class="btn ghost" dir="ltr" href="tel:${esc(o.phone)}">${esc(o.phone)}</a></div>
  ${o.mode === 'livraison' ? `<div>${esc([o.area, o.address].filter(Boolean).join(' · '))}</div>` : ''}
  ${o.gps ? `<a class="btn ghost" target="_blank" rel="noopener" href="${mapsLink(lat, lng)}">📍 ${t('map')}</a> <small class="muted" dir="ltr">${esc(o.gps)}</small>` : ''}
  <ul>${o.items.map(i => `<li><bdi>${i.qty} × ${esc(i.name)}</bdi></li>`).join('')}</ul>
  ${o.note ? `<div>📝 ${esc(o.note)}</div>` : ''}${o.reason ? `<div>${t('reason')}: ${esc(o.reason)}</div>` : ''}
  ${next ? `<div class="row"><button class="ok" data-status="${next[0]}">${t(next[1])}</button></div><div class="row"><input data-reason placeholder="${t('reason')}" maxlength="200" style="flex:1;width:auto;min-width:160px"><button class="danger" data-status="annulée">${t('reject')}</button></div>` : ''}</div>`;
}
// Remplace le HTML seulement s'il change, et jamais pendant que l'utilisateur écrit dedans.
function paint(el, html, force) {
  if (!force && (el._html === html || (el.contains(document.activeElement) && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) || [...el.querySelectorAll('[data-reason]')].some(i => i.value))) return;
  el._html = html; el.innerHTML = html;
}
async function orderClick(e, reload) {
  const b = e.target.closest('[data-status]'); if (!b) return false;
  const card = b.closest('[data-order]'); b.disabled = true;
  try { await api('/api/status', { id: +card.dataset.order, status: b.dataset.status, reason: card.querySelector('[data-reason]')?.value || '' }); await reload(true); }
  catch (x) { toast(x.message); b.disabled = false; }
  return true;
}
