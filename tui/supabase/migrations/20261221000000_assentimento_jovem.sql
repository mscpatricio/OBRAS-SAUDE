-- Faixa de 10 a 17 anos: além do consentimento do adulto, o próprio jovem dá o assentimento pela voz.
alter type tipo_consentimento add value if not exists 'assentimento_do_jovem';
