import collections

LOCAL = {'Rock':'Рок','Jazz':'Джаз','Classical':'Классика','Pop':'Поп','Electronic':'Электроника','Blues':'Блюз',
'Alternative':'Альтернатива','Anime':'Аниме','African':'Африканская музыка','Arabic':'Арабская музыка','Brazilian':'Бразильская музыка',
"Children's Music":'Детская музыка','Chinese':'Китайская музыка','Christian':'Христианская музыка','Comedy':'Юмор','Country':'Кантри',
'Cuban':'Кубинская музыка','Dance':'Танцевальная музыка','Disney':'Дисней','Easy Listening':'Лёгкая музыка','Enka':'Энка',
'Fitness & Workout':'Музыка для тренировок','Folk':'Фолк','French Pop':'Французская поп-музыка','German Folk':'Немецкий фолк',
'German Pop':'Немецкая поп-музыка','Hip-Hop/Rap':'Хип-хоп и рэп','Holiday':'Праздничная музыка','Hörspiele':'Аудиоспектакли',
'Indian':'Индийская музыка','Inspirational':'Вдохновляющая музыка','Instrumental':'Инструментальная музыка','Jewish Music':'Еврейская музыка',
'Karaoke':'Караоке','Korean':'Корейская музыка','Latin':'Латиноамериканская музыка','Marching':'Марши','New Age':'Нью-эйдж',
'Orchestral':'Оркестровая музыка','Reggae':'Регги','Russian':'Русская музыка','Singer/Songwriter':'Авторская песня','Soundtrack':'Саундтреки',
'Spoken Word':'Разговорный жанр','Tarab':'Тараб','Turkish':'Турецкая музыка','Vocal':'Вокальная музыка','Worldwide':'Музыка мира'}


def format_catalog(data):
    groups=data['genres'];counts=collections.Counter(g.get('source_name',g['name']) for g in groups)
    by_id={g['source_id']:g for g in groups}
    for genre in groups:genre['source_name']=genre.get('source_name',genre['name'])
    for genre in groups:
        name=genre['source_name']
        if genre['parent_source_id']==34 and name in LOCAL:
            name=f'{LOCAL[name]} / {name}'
        elif counts[name]>1:
            parent=by_id.get(genre['parent_source_id'],{}).get('source_name','Music')
            name=f'{name} — {parent} [{genre["source_id"]}]'
        if len(name)>80:name=name[:65]+f' [{genre["source_id"]}]'
        genre['name']=name
    assert len({g['name'] for g in groups})==len(groups)
    assert len({t['track_id'] for t in data['tracks']})==len(data['tracks'])
    assert all(0<t['track_id']<2**63 for t in data['tracks'])
    data['membership_note']='Одна запись tracks соответствует композиции в одном жанровом чарте. Одна композиция может присутствовать в разных жанрах. Внутри жанра названия и исполнители дедуплицированы.'
    return data
