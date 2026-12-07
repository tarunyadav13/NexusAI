FROM postgres:16-alpine

RUN apk add --no-cache curl unzip ruby

WORKDIR /tmp/aw
RUN curl -L https://github.com/Microsoft/sql-server-samples/releases/download/adventureworks/AdventureWorks-oltp-install-script.zip -o aw.zip \
    && unzip aw.zip \
    && curl -L https://raw.githubusercontent.com/lorint/AdventureWorks-for-Postgres/master/update_csvs.rb -o update_csvs.rb \
    && curl -L https://raw.githubusercontent.com/lorint/AdventureWorks-for-Postgres/master/install.sql -o /docker-entrypoint-initdb.d/01_adventureworks.sql \
    && ruby update_csvs.rb \
    && sed -i "s|'./|'/tmp/aw/|g" /docker-entrypoint-initdb.d/01_adventureworks.sql

COPY init_enterprise.sql /docker-entrypoint-initdb.d/02_enterprise_setup.sql