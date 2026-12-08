# Вычислительный сервер GNS3 с образами Cisco IOS on Unix (IOL).
# Версия должна совпадать с версией GUI и контроллера на macOS.
# Образ gns3/gns3-server собирается проектом GNS3 для linux/amd64;
# на Apple Silicon он выполняется через Rosetta, встроенную в Docker Desktop.
FROM gns3/gns3-server:2.2.63

# Сервер и IOL работают от непривилегированного пользователя,
# как в штатной виртуальной машине GNS3. В базовом образе уже есть пользователь
# ubuntu (UID 1000, группы libvirt и ubridge) — переименовываем его в gns3.
RUN usermod --login gns3 --home /home/gns3 --move-home --shell /bin/bash ubuntu \
    && groupmod --new-name gns3 ubuntu \
    && install -d -o gns3 -g gns3 \
        /home/gns3/GNS3 \
        /home/gns3/GNS3/images \
        /home/gns3/GNS3/images/IOU \
        /home/gns3/GNS3/projects \
        /home/gns3/.config/GNS3

# Rosetta не запускает x86-64-программы с эффективными файловыми возможностями
# (execve завершается с EPERM). Для каналов между узлами достаточно UDP-сокетов,
# поэтому возможности cap_net_admin и cap_net_raw снимаются копированием файла
# без расширенных атрибутов.
RUN for bin in /usr/bin/ubridge /usr/bin/dynamips; do \
        cat "$bin" > "$bin.tmp" && chmod 755 "$bin.tmp" && mv "$bin.tmp" "$bin"; \
    done

# Настройки лежат в пользовательском каталоге: рядом сервер хранит
# собственные файлы состояния (gns3_controller.conf, gns3_server.conf)
COPY --chown=gns3:gns3 gns3_server.conf /home/gns3/.config/GNS3/gns3_server.conf

ENV HOME=/home/gns3
USER gns3
WORKDIR /server

EXPOSE 3080
CMD ["python3", "-m", "gns3server", "--config", "/home/gns3/.config/GNS3/gns3_server.conf", "--port", "3080"]
