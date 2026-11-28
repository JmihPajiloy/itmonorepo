# Источник по Secret Net

Этот файл содержит технические основания для подготовки текста и не включается в отчёт. По запросу пользователя библиография и ссылки в квадратных скобках из Word-файла исключены.

Код Безопасности. Secret Net 7. Руководство администратора. Настройка механизмов защиты. RU.88338853.501410.015 91 3. 2018.

[Электронная копия руководства разработчика](https://internet-lab.ru/sites/internet-lab.ru/files/inline-files/Secret_Net_Admin_Guide_Security_Settings.pdf), просмотрена 14.11.2026. Копия размещена на стороннем сайте; это документация разработчика, а не инструкция автора сайта.

В текущей работе использованы:

- С. 29: административная смена пароля в программе управления пользователями либо оснастке ОС; команда «Смена пароля» («Задать пароль»); предъявление всех персональных идентификаторов, хранящих пароль, и статус «Обработан».
- С. 47: для усиленной аутентификации по паролю необходимо сохранение пароля в БД Secret Net; сохранение при смене пользователем или администратором.
- С. 213: событие 1094 «Изменен пароль пользователя», тип «Аудит успехов», SID пользователя и инициатор операции.

Порядок описан для Secret Net 7. Его нельзя автоматически переносить на Secret Net Studio или Secret Net LSP. В частности, ограничения административной смены пароля из предоставленного руководства Secret Net Studio — C не выдаются за требования Secret Net 7. Восстановление забытого пароля и проверка нового входа описывают предусмотренные действия; реальные изменения на стенде не проводились.

## Другие технические материалы

К этим материалам обращались 13.11.2026 при подготовке остальных процедур:

- Microsoft. [Смена и сброс локального пароля Windows](https://support.microsoft.com/en-us/windows/security/change-or-reset-your-local-account-password-in-windows).
- Microsoft Learn. [Управление пользователями Active Directory](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage-user-accounts-in-windows-server) и [временный допуск прежнего пароля NTLM](https://learn.microsoft.com/en-us/troubleshoot/windows-server/windows-security/new-setting-modifies-ntlm-network-authentication).
- Dell. [Пароли BIOS и восстановление доступа](https://www.dell.com/support/kbdoc/en-us/000131024/how-to-clear-the-bios-password).
- TP-Link. [Archer C50 V6.2 User Guide](https://static.tp-link.com/upload/manual/2024/202412/20241218/1910013830_Archer%20C50%28EU%29_UG_REV6.2.0.pdf), разделы 4.6.1 и 4.13.3.
- Microsoft. [Смена и сброс PIN-кода Windows](https://support.microsoft.com/en-au/windows/security/change-or-reset-your-pin-in-windows).
- Рутокен. [Начало работы с устройствами и смена PIN-кодов](https://dev.rutoken.ru/pages/viewpage.action?pageId=220135430).
