import asyncio,os,re
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from io import BytesIO
import httpx,qrcode
from dotenv import load_dotenv
from aiogram import Bot,Dispatcher,F
from aiogram.filters import CommandStart
from aiogram.types import Message,CallbackQuery,InlineKeyboardButton,InlineKeyboardMarkup,KeyboardButton,ReplyKeyboardMarkup,ReplyKeyboardRemove,BufferedInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State,StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
load_dotenv()
TOKEN=os.getenv('TELEGRAM_BOT_TOKEN',''); API=os.getenv('BOT_API_URL','http://127.0.0.1:8000/api/v1').rstrip('/'); SECRET=os.getenv('BOT_SERVICE_TOKEN',''); CLINIC=int(os.getenv('BOT_CLINIC_ID','1'))
router=Dispatcher(storage=MemoryStorage())
class Setup(StatesGroup):
    consent=State();contact=State()
class Booking(StatesGroup):
    service=State();doctor=State();day=State();slot=State();confirm=State()
async def api(uid,route,method='GET',data=None,params=None):
    async with httpx.AsyncClient(timeout=12) as client:
        resp=await client.request(method,API+route,headers={'X-Bot-Token':SECRET,'X-Telegram-User-Id':str(uid)},json=data,params=params)
        if not resp.is_success:
            try: result=resp.json()
            except ValueError: result={}
            detail=result.get('detail','So‘rov bajarilmadi') if isinstance(result,dict) else 'So‘rov bajarilmadi'
            raise RuntimeError(f'API {resp.status_code}: {detail}')
        return resp.json()
def kb(items): return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label,callback_data=value)] for label,value in items])
async def tr(state,uz,ru): return ru if (await state.get_data()).get('lang')=='ru' else uz
async def menu(message,state):
    await state.set_state(None)
    await message.answer(await tr(state,'Asosiy menyu','Главное меню'),reply_markup=kb([(await tr(state,'Qabulga yozilish','Записаться'),'book'),(await tr(state,'Mening navbatlarim','Мои записи'),'mine'),(await tr(state,'Klinika manzili','Адрес клиники'),'address'),(await tr(state,'Retseptlarim','Мои рецепты'),'rx:list'),(await tr(state,'Dorixonalar va xarita','Аптеки и карта'),'ph:directory'),(await tr(state,'Qoldiqni qidirish','Поиск остатков'),'ph:search'),(await tr(state,'Til','Язык'),'language')]))
@router.message(CommandStart())
async def start(m:Message,state:FSMContext):
    await state.clear();await m.answer('Til / Язык',reply_markup=kb([('O‘zbekcha','lang:uz'),('Русский','lang:ru')]))
@router.callback_query(F.data=='language')
async def language(c:CallbackQuery,state:FSMContext): await c.answer();await start(c.message,state)
@router.callback_query(F.data.startswith('lang:'))
async def select_lang(c:CallbackQuery,state:FSMContext):
    await c.answer();await state.update_data(lang=c.data.split(':')[1]);await state.set_state(Setup.consent)
    await c.message.answer(await tr(state,'Qabulni boshqarish uchun ism va telefon raqamingiz saqlanadi. Rozimisiz? (Demo tizim: haqiqiy ma’lumot kiritmang.)','Для записи сохраняются имя и номер телефона. Вы согласны? (Демо: не вводите реальные данные.)'),reply_markup=kb([(await tr(state,'Roziman','Согласен'),'consent'),(await tr(state,'Rad etish','Отказ'),'decline')]))
@router.callback_query(Setup.consent,F.data=='decline')
async def decline(c:CallbackQuery,state:FSMContext): await c.answer();await state.clear();await c.message.answer('Roziliksiz yozilish mumkin emas. /start')
@router.callback_query(Setup.consent,F.data=='consent')
async def consent(c:CallbackQuery,state:FSMContext):
    await c.answer();await state.set_state(Setup.contact);await c.message.answer(await tr(state,'O‘z kontaktingizni yuboring','Отправьте свой контакт'),reply_markup=ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=await tr(state,'Kontakt yuborish','Отправить контакт'),request_contact=True)]],resize_keyboard=True,one_time_keyboard=True))
@router.message(Setup.contact,F.contact)
async def contact(m:Message,state:FSMContext):
    if m.contact.user_id!=m.from_user.id: return await m.answer('Faqat o‘z kontaktingizni yuboring / Только свой контакт')
    phone='+'+re.sub(r'\D','',m.contact.phone_number)
    try: await api(m.from_user.id,'/patients/','POST',{'phone':phone,'name':m.from_user.full_name,'consent':True,'language':(await state.get_data()).get('lang','uz')})
    except RuntimeError as e: return await m.answer(str(e))
    await m.answer('OK',reply_markup=ReplyKeyboardRemove());await menu(m,state)
@router.callback_query(F.data=='menu')
async def back(c:CallbackQuery,state:FSMContext): await c.answer();await menu(c.message,state)
@router.callback_query(F.data=='book')
async def book(c:CallbackQuery,state:FSMContext):
    await c.answer();await state.update_data(move_id=None);await state.set_state(Booking.service)
    try:
        services=await api(c.from_user.id,f'/clinics/{CLINIC}/services/');lang=(await state.get_data()).get('lang','uz')
        await c.message.answer(await tr(state,'Xizmatni tanlang','Выберите услугу'),reply_markup=kb([(f"{s['name_'+lang]} · {s['duration_min']} min · {s['price']}",f"s:{s['id']}") for s in services]+[('↩ Menu','menu')]))
    except RuntimeError as e: await c.message.answer(str(e))
@router.callback_query(Booking.service,F.data.startswith('s:'))
async def service(c:CallbackQuery,state:FSMContext):
    await c.answer();sid=int(c.data.split(':')[1]);await state.update_data(service=sid);await state.set_state(Booking.doctor)
    try:
        ds=await api(c.from_user.id,f'/clinics/{CLINIC}/doctors/',params={'service':sid});await c.message.answer(await tr(state,'Shifokorni tanlang','Выберите врача'),reply_markup=kb([(d['full_name'],f"d:{d['id']}") for d in ds]+[('↩ Menu','menu')]))
    except RuntimeError as e: await c.message.answer(str(e))
async def days(c,state):
    await state.set_state(Booking.day);today=datetime.now(ZoneInfo('Asia/Tashkent')).date();await c.message.answer(await tr(state,'Kun tanlang','Выберите день'),reply_markup=kb([(str(today+timedelta(days=i)),f'day:{today+timedelta(days=i)}') for i in range(14)]+[('↩ Menu','menu')]))
@router.callback_query(Booking.doctor,F.data.startswith('d:'))
async def doctor(c:CallbackQuery,state:FSMContext): await c.answer();await state.update_data(doctor=int(c.data.split(':')[1]));await days(c,state)
@router.callback_query(Booking.day,F.data.startswith('day:'))
async def day(c:CallbackQuery,state:FSMContext):
    await c.answer();d=await state.get_data()
    try:
        slots=await api(c.from_user.id,'/slots/',params={'doctor':d['doctor'],'service':d['service'],'date':c.data[4:]});await state.update_data(slots=slots);await state.set_state(Booking.slot)
        await c.message.answer(await tr(state,'Vaqt tanlang','Выберите время') if slots else await tr(state,'Bo‘sh vaqt yo‘q','Нет свободного времени'),reply_markup=kb([(datetime.fromisoformat(s).strftime('%H:%M'),f't:{i}') for i,s in enumerate(slots)]+[('↩ Sana / Дата','days'),('Menu','menu')]))
    except RuntimeError as e: await c.message.answer(str(e))
@router.callback_query(F.data=='days')
async def dates(c:CallbackQuery,state:FSMContext): await c.answer();await days(c,state)
@router.callback_query(Booking.slot,F.data.startswith('t:'))
async def slot(c:CallbackQuery,state:FSMContext):
    await c.answer();d=await state.get_data();i=int(c.data[2:]);slots=d.get('slots',[])
    if not 0<=i<len(slots): return
    await state.update_data(start_at=slots[i]);await state.set_state(Booking.confirm);await c.message.answer(await tr(state,'Tasdiqlaysizmi? ','Подтвердить? ')+slots[i].replace('T',' ')[:16],reply_markup=kb([(await tr(state,'Tasdiqlash','Подтвердить'),'confirm'),('↩ Menu','menu')]))
@router.callback_query(Booking.confirm,F.data=='confirm')
async def confirm(c:CallbackQuery,state:FSMContext):
    await c.answer();d=await state.get_data();await state.set_state(None)
    try:
        a=await api(c.from_user.id,f"/appointments/{d['move_id']}/reschedule/" if d.get('move_id') else '/appointments/','POST',{'doctor':d['doctor'],'service':d['service'],'start_at':d['start_at']});await card(c.message,a)
    except RuntimeError as e: await c.message.answer(str(e))
    await menu(c.message,state)
async def card(message,a):
    image=BytesIO();qrcode.make(a['qr_token']).save(image,format='PNG')
    await message.answer_photo(BufferedInputFile(image.getvalue(),filename='checkin.png'),caption=f"{a['service']} — {a['doctor']}\n{a['start_at'][:16]} · xona {a['room']}\n{a['status']}\nQR: {a['qr_token']}",reply_markup=kb([('Ko‘chirish / Перенос',f"move:{a['id']}:{a['doctor_id']}:{a['service_id']}"),('Bekor / Отмена',f"askcancel:{a['id']}")]))
@router.callback_query(F.data=='mine')
async def mine(c:CallbackQuery,state:FSMContext):
    await c.answer()
    try:
        records=await api(c.from_user.id,'/patients/me/appointments/')
        if not records: await c.message.answer(await tr(state,'Navbat yo‘q','Нет записей'))
        for a in records: await card(c.message,a)
    except RuntimeError as e: await c.message.answer(str(e))
@router.callback_query(F.data=='address')
async def address(c:CallbackQuery):
    await c.answer()
    try:
        d=await api(c.from_user.id,f'/clinics/{CLINIC}/');await c.message.answer(f"{d['name']}\n{d['address']}\n{d['phone']}")
    except RuntimeError as e: await c.message.answer(str(e))
@router.callback_query(F.data.startswith('move:'))
async def move(c:CallbackQuery,state:FSMContext):
    await c.answer();_,a,d,s=c.data.split(':');await state.update_data(move_id=int(a),doctor=int(d),service=int(s));await days(c,state)
@router.callback_query(F.data.startswith('askcancel:'))
async def askcancel(c:CallbackQuery):
    await c.answer();aid=c.data.split(':')[1];await c.message.answer('Bekor qilishni tasdiqlang / Подтвердите отмену',reply_markup=kb([('Tasdiqlash / Да',f'action:{aid}:cancelled'),('Menu','menu')]))
@router.callback_query(F.data.startswith('action:'))
async def action(c:CallbackQuery):
    await c.answer();_,aid,to=c.data.split(':')
    try: await api(c.from_user.id,f'/appointments/{aid}/transition/','POST',{'to':to});await c.message.answer('OK')
    except RuntimeError as e: await c.message.answer(str(e))
@router.callback_query(F.data.startswith('rate:'))
async def rate(c:CallbackQuery):
    await c.answer();_,aid,rating=c.data.split(':')
    try: await api(c.from_user.id,'/feedback/','POST',{'appointment':int(aid),'rating':int(rating)});await c.message.answer('Rahmat / Спасибо')
    except RuntimeError as e: await c.message.answer(str(e))
# New pharmacy feature handlers; existing booking handlers remain unchanged.
class PharmacySearch(StatesGroup):
    query=State()

async def private_callback(c):
    if not c.message or c.message.chat.type!='private':
        await c.answer('Faqat shaxsiy chat / Только личный чат',show_alert=True)
        return False
    await c.answer()
    return True

@router.callback_query(F.data=='rx:list')
async def rx_list(c:CallbackQuery,state:FSMContext):
    if not await private_callback(c): return
    await state.set_state(None)
    try:
        records=await api(c.from_user.id,'/patients/me/prescriptions/')
        if not records: await c.message.answer(await tr(state,'Retseptlar yo‘q','Рецептов нет'))
        for item in records[:30]:
            status=await tr(state,'Bekor qilingan','Отменён') if item['revoked'] else await tr(state,'Yozilgan','Записан')
            text=f"#{item['id']} · {status}\n{item['medicine']}\n{item['doctor']} · {item['clinic']}\n{item['issued_at'][:16]}"
            if item['demo']: text+='\nDEMO'
            if not item['revoked'] and item['instructions']: text+='\n'+item['instructions']
            await c.message.answer(text,protect_content=True)
    except (RuntimeError,httpx.HTTPError): await c.message.answer(await tr(state,'Retseptlarni olish imkoni bo‘lmadi.','Не удалось получить рецепты.'))
    await menu(c.message,state)

@router.callback_query(F.data=='ph:directory')
async def ph_directory(c:CallbackQuery,state:FSMContext):
    if not await private_callback(c): return
    await state.set_state(None)
    try:
        rows=await api(c.from_user.id,'/pharmacies/')
        if not rows: return await c.message.answer(await tr(state,'Dorixonalar kiritilmagan','Аптеки не добавлены'),reply_markup=kb([('Menu','menu')]))
        await c.message.answer(await tr(state,'Xaritada ko‘rish uchun dorixonani tanlang. DEMO — shartli manzil.','Выберите аптеку для карты. DEMO — вымышленный адрес.'),reply_markup=kb([(p['name'][:50]+(' · DEMO' if p['demo'] else ''),f"ph:loc:{p['id']}") for p in rows[:100]]+[('Menu','menu')]))
    except (RuntimeError,httpx.HTTPError): await c.message.answer(await tr(state,'Dorixonalar ro‘yxatini olish imkoni bo‘lmadi.','Не удалось получить список аптек.'))

@router.callback_query(F.data.startswith('ph:loc:'))
async def ph_location(c:CallbackQuery,state:FSMContext):
    if not await private_callback(c): return
    await state.set_state(None)
    try:
        p=await api(c.from_user.id,f"/pharmacies/{int(c.data.rsplit(':',1)[1])}/")
        await c.message.answer(f"{p['name']}"+(' · DEMO' if p['demo'] else '')+f"\n{p['address']}\n{p['phone']}")
        await c.message.answer_location(latitude=p['latitude'],longitude=p['longitude'])
    except (RuntimeError,httpx.HTTPError,ValueError): await c.message.answer(await tr(state,'Manzilni olish imkoni bo‘lmadi.','Не удалось получить адрес.'))
    await menu(c.message,state)

@router.callback_query(F.data=='ph:search')
async def ph_search(c:CallbackQuery,state:FSMContext):
    if not await private_callback(c): return
    await state.set_state(PharmacySearch.query)
    await c.message.answer(await tr(state,'Tekshirilgan xavfi past retseptsiz mahsulot nomini yozing. Demo: Demo mahsulot A.','Введите название проверенного низкорискового безрецептурного товара. Демо: Demo mahsulot A.'),reply_markup=kb([('Menu','menu')]))

async def show_stock(message,uid,state,query):
    try:
        rows=await api(uid,'/pharmacy-stock/',params={'q':query})
        if not rows: await message.answer(await tr(state,'Ma’lumot topilmadi.','Нет данных.'))
        for row in rows[:20]:
            p=row['pharmacy']; status=row['status']
            label=await tr(state,'Mavjud','В наличии') if status=='available' else await tr(state,'Tugagan','Нет') if status=='out' else await tr(state,'Ma’lumot eskirgan','Данные устарели')
            quantity='' if row['quantity'] is None else f" · {row['quantity']}"
            await message.answer(f"{row['medicine']}\n{p['name']}"+(' · DEMO' if p['demo'] else '')+f"\n{label}{quantity}\n{row['checked_at'][:16]}",reply_markup=kb([(await tr(state,'Xaritada','На карте'),f"ph:loc:{p['id']}")]))
    except (RuntimeError,httpx.HTTPError): await message.answer(await tr(state,'Qoldiq ma’lumotini olish imkoni bo‘lmadi.','Не удалось получить остатки.'))
    await message.answer(await tr(state,'Qoldiqni qayta tekshirishingiz mumkin.','Можно повторно проверить остатки.'),reply_markup=kb([(await tr(state,'Yangilash','Обновить'),'ph:refresh'),(await tr(state,'Boshqa qidiruv','Другой поиск'),'ph:search'),('Menu','menu')]))

@router.message(PharmacySearch.query,F.text,F.chat.type=='private')
async def ph_query(m:Message,state:FSMContext):
    await state.set_state(None)
    query=m.text.strip()[:100]
    await state.update_data(pharmacy_query=query)
    await show_stock(m,m.from_user.id,state,query)

@router.callback_query(F.data=='ph:refresh')
async def ph_refresh(c:CallbackQuery,state:FSMContext):
    if not await private_callback(c): return
    query=(await state.get_data()).get('pharmacy_query')
    if not query:
        await state.set_state(PharmacySearch.query)
        return await c.message.answer(await tr(state,'Mahsulot nomini yozing.','Введите название товара.'))
    await state.set_state(None)
    await show_stock(c.message,c.from_user.id,state,query)

async def main():
    if not TOKEN or not SECRET: raise RuntimeError('TELEGRAM_BOT_TOKEN va BOT_SERVICE_TOKEN kerak')
    async with Bot(TOKEN) as bot: await router.start_polling(bot)
if __name__=='__main__': asyncio.run(main())
