# Hydraulic dataset validation

Structural and numeric checks passed **True**. The archive matches the original local SHA-256 **True**.

Archive SHA-256 `24128aad2ee45eea7e6b63ebbd9992cdf25d0483a2cebefbfc13bc69079af1f2`. Total finite sensor observations **96,314,400**. The baseline identifies the local copy. It is not a publisher-signed checksum.

Helwig, N., Pignanelli, E. and Schütze, A. (2015) [Condition monitoring of hydraulic systems](https://doi.org/10.24432/C5CW21). UCI Machine Learning Repository, donated April 2018. The ZeMA experimental rig repeated 60-second load cycles while component conditions varied. The accompanying [I2MTC paper](https://doi.org/10.1109/I2MTC.2015.7151267) describes the experiment. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) requires credit, a licence link and identification of changes. Only derived statistics and replay offsets are generated here.

## Sensor matrices

TSV rows represent cycles. Widths are observed sample counts per row. SD is the population standard deviation of finite observations.

|ID|Quantity|Unit|Hz|Rows|Widths|N|Min|Mean|SD|Max|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
|CE|Virtual cooling efficiency|%|1|2205|60|132,300|17.042|31.2991|11.5779|48.777|
|CP|Virtual cooling power|kW|1|2205|60|132,300|1.016|1.8084|0.279326|2.909|
|EPS1|Motor power|W|100|2205|6000|13,230,000|2097.8|2495.51|218.222|2995.2|
|FS1|Volume flow|L/min|10|2205|600|1,323,000|0|6.19855|3.21383|20.479|
|FS2|Volume flow|L/min|10|2205|600|1,323,000|8.764|9.64945|0.449489|10.453|
|PS1|Pressure|bar|100|2205|6000|13,230,000|133.13|160.485|16.1333|191.92|
|PS2|Pressure|bar|100|2205|6000|13,230,000|0|109.38|48.1032|167.77|
|PS3|Pressure|bar|100|2205|6000|13,230,000|0|1.75323|0.934707|18.828|
|PS4|Pressure|bar|100|2205|6000|13,230,000|0|2.60027|4.29761|10.266|
|PS5|Pressure|bar|100|2205|6000|13,230,000|8.318|9.16332|0.576599|10.041|
|PS6|Pressure|bar|100|2205|6000|13,230,000|8.268|9.07936|0.549927|9.91|
|SE|Efficiency factor|%|1|2205|60|132,300|0|55.2879|25.6422|100.6|
|TS1|Temperature|°C|1|2205|60|132,300|34.984|45.4246|7.99253|58.207|
|TS2|Temperature|°C|1|2205|60|132,300|40.707|50.366|7.3956|62.176|
|TS3|Temperature|°C|1|2205|60|132,300|38.145|47.6621|7.45058|59.539|
|TS4|Temperature|°C|1|2205|60|132,300|30.355|40.7357|8.10632|53.145|
|VS1|Vibration|mm/s|1|2205|60|132,300|0.483|0.613315|0.0804605|2.546|

## File inventory and exceptions

|File|Bytes|Rows × expected width|Missing|Non-numeric|Non-finite|Invalid labels|Bad rows|SHA-256|
|---|---:|---|---:|---:|---:|---:|---:|---|
|CE.txt|911516|2205 × 60|0|0|0|0|0|2adc6e258be8e3b7a303b7962f485a7984099cea21248c3bf9f18c7d87283c09|
|CP.txt|779343|2205 × 60|0|0|0|0|0|63f60132cb5a30879c6f5c73640a39c69e416013195fe62dafe5133b0747baf4|
|description.txt|4044|Prose|—|—|—|—|—|a115e362976a4532bc7d28c471caa257514584bb3f4f6f06f760ca1236761a63|
|EPS1.txt|87411594|2205 × 6000|0|0|0|0|0|2a8d13ca793bb36c0ec4afd27b0103b97b3c1b5a176677be5e7a2ae98c277ab9|
|FS1.txt|7581926|2205 × 600|0|0|0|0|0|7ff09b17047f776befc136b7902bc7bd4419f96dc107a7ae94d8c412effe0375|
|FS2.txt|8271923|2205 × 600|0|0|0|0|0|5ee983f88e15ee054846b183224ebcab568b07e3bbe70a4f7f838e603cf1177f|
|profile.txt|31196|2205 × 5|0|0|0|0|0|867987ca884b2f0fd607ad3918329eba887d095af2befa21122cea518eaa584a|
|PS1.txt|91391892|2205 × 6000|0|0|0|0|0|168e2e663bb511043a15a9c978b93a6e0280b27b113133d0a26f738170af39c0|
|PS2.txt|82373611|2205 × 6000|0|0|0|0|0|2c283dac9a874828ac98badd172a136d52b1de580afb05311c47dc02e5e420c5|
|PS3.txt|69916801|2205 × 6000|0|0|0|0|0|e671e83d99f37bcfe001fed22cb429002a9da8cad026f8abe4c1b7b284c8637f|
|PS4.txt|46698180|2205 × 6000|0|0|0|0|0|fb58417e4a2c4f11d5614b31813b6942eb97f50690688d045090e3e4db2b252f|
|PS5.txt|77776429|2205 × 6000|0|0|0|0|0|42b08cddc1fda06ae0b1c665e208680deb7ad1fff9b9cd9b9879a5820fdf4eca|
|PS6.txt|77875407|2205 × 6000|0|0|0|0|0|9588d363210ab250cf179d930b6b8831643b55bfd8460e54374df18f37456573|
|SE.txt|824838|2205 × 60|0|0|0|0|0|4c04994cb28b82c001b4931acecf8099e9fe5c864f361c0a7435fbf8745361a1|
|TS1.txt|904586|2205 × 60|0|0|0|0|0|49cae5e9013d8e230698d95f53a98bb77fedfe3c86985b812cf701dcc9ef06d8|
|TS2.txt|910594|2205 × 60|0|0|0|0|0|34115a5b86886d83c0592c1ed259605634a8c83d3a051e97bf3e5790f1db58fa|
|TS3.txt|908805|2205 × 60|0|0|0|0|0|cc271852b4caad39a3b8f5c36d948b57f6cab761dad8b4c7bdd7cb7e99c0b980|
|TS4.txt|910127|2205 × 60|0|0|0|0|0|548b903f7cd4ea7f2497c0063bdda4bdf8793d55ff43a7d694b8cb835eaf2f55|
|VS1.txt|778499|2205 × 60|0|0|0|0|0|a6227d9bcb807ee9835c32e73834d3eb9262f0f5cad1b176ca10c473ced25e99|
|documentation.txt|4719|Prose|—|—|—|—|—|9fe5ce23d5b850df9bf38335588aa98601475b42b7551d10e84b1d075f7b62b4|

The five profile columns encode cooler, valve, pump, accumulator and steady-state status. See the JSON for frequencies, observed widths and the first erroneous positions. The two prose files are hashed only.

## Limits of interpretation

No historic wall clock or inter-cycle gaps can be recovered. Cycle offsets are calculated from sample indices and nominal rates. Numeric validity cannot establish calibration or physical plausibility. Results from one test rig do not establish deployment reliability. The selected five channels yield 12,720 events per complete cycle.
