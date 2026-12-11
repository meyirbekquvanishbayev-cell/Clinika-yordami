from django import template
register=template.Library()
@register.filter
def status_ru(value):
    return {'booked':'Записан','confirmed':'Подтверждено','arrived':'Прибыл','in_progress':'На приёме','completed':'Завершено','cancelled':'Отменено','no_show':'Не пришёл'}.get(value,value)
