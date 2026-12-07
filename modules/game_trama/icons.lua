-- A Trama: the picture of each Grande Mito, Mito Jurado and Mito, by
-- "<sector>/<slot>" (the fronteiras' sector is "fronteira:<a>-<b>"). Made
-- by tools/trama/make_icons.lua from the server's cells and effect keys;
-- run it again when the cells change. The server's own `icon` key, when a
-- cell has one, wins; a cell missing here keeps its tag's icon.
--   asc:<file>   the Ascensão's art (game_ascensao/images)
--   spell:<words> the game's spell icon
--   sigil:<name> a generated sigil (game_trama/images/sigil_<name>)

TramaIcons = {
    ['coracao/H0'] = 'sigil:coracao_H0', -- sigil
    ['druid/G1'] = 'asc:magias/estilhaco', -- skill.druid.estilhaco_de_gelo
    ['druid/G2'] = 'asc:magias/muralha', -- skill.druid.muralha_glacial
    ['druid/G3'] = 'asc:magias/raizes', -- skill.druid.raizes_errantes
    ['druid/J1'] = 'sigil:druid_J1', -- sigil
    ['fortuna/G1'] = 'sigil:fortuna_G1', -- sigil
    ['fortuna/G2'] = 'sigil:fortuna_G2', -- sigil
    ['fortuna/G3'] = 'sigil:fortuna_G3', -- sigil
    ['fortuna/J1'] = 'sigil:fortuna_J1', -- sigil
    ['knight/G1'] = 'asc:magias/corte', -- skill.knight.corte_sismico
    ['knight/G2'] = 'asc:magias/salto', -- skill.knight.salto_do_tita
    ['knight/G3'] = 'asc:magias/gancho', -- skill.knight.gancho_do_carrasco
    ['knight/J1'] = 'sigil:knight_J1', -- sigil
    ['knight/M1'] = 'spell:exori ico', -- text
    ['knight/M3'] = 'spell:exori gran', -- knight.juggernaut.magnet
    ['monk/G1'] = 'asc:magias/palma', -- skill.monk.palma_sonica
    ['monk/G2'] = 'asc:magias/chute', -- skill.monk.chute_do_dragao
    ['monk/G3'] = 'asc:magias/passo', -- skill.monk.passo_fantasma
    ['monk/J1'] = 'sigil:monk_J1', -- sigil
    ['monk/M3'] = 'asc:monk/circulo_monk_whirlwind_2', -- monk.whirlwind.whirl
    ['monk/M4'] = 'asc:monk/circulo_monk_tigerclaw_2', -- monk.tigerclaw.sequence
    ['paladin/G1'] = 'asc:magias/flecha', -- skill.paladin.flecha_do_crepusculo
    ['paladin/G2'] = 'asc:magias/juizo', -- skill.paladin.chuva_de_juizo
    ['paladin/G3'] = 'asc:magias/lanca', -- skill.paladin.lanca_ricochete
    ['paladin/J1'] = 'sigil:paladin_J1', -- sigil
    ['paladin/M1'] = 'spell:exori con', -- text
    ['paladin/M4'] = 'asc:paladin/reliquia_paladin_arco', -- paladin.relic.arco
    ['sorcerer/G1'] = 'asc:magias/raio', -- skill.sorcerer.raio_arcano
    ['sorcerer/G2'] = 'asc:magias/meteoro', -- skill.sorcerer.meteoro
    ['sorcerer/G3'] = 'asc:magias/esfera', -- skill.sorcerer.esfera_do_vazio
    ['sorcerer/J1'] = 'sigil:sorcerer_J1', -- sigil
    ['sorcerer/M3'] = 'asc:sorcerer/reliquia_sorcerer_supernova', -- sorcerer.relic.supernova
}
