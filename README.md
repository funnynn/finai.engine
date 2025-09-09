# finai.engine

# 發票類型 
1. 各類收據: 使用者登入->匯入收據->判斷屬於哪一種收據(三聯式發票OR其他各類收據)->判斷賣方->查表判斷->買方->查表
2. 電子發票類" API 24Hr串接

# 資料庫
1. 將常見的買賣方放進資料庫

# 產生傳票
1. 每一張發票產生兩個**會計項目**分別對應到不同**摘要**
2. 如登入者為買方, 中華電信發票, 產生會計項目(郵電費+進項稅額)對應到摘要(電信費+(發票號碼))
3. 如登入者為賣方, 開三聯式發票, 產生會計項目(營業收入+銷項稅額)對應到摘要(電信費+(發票號碼))
4. 如登入者無法判斷是買方或賣方, 則以買方為預設, 如交通憑證, 產生會計項目(交通費+進項稅額)對應到摘要(車資+(發票號碼))
5. 日期為(發票號碼日期), 編號為(發票號碼日期+流水碼)
6. 傳票標題有**現金**及**應付費用**兩個選項
7. *當車票有**銷售時間**及**搭乘時間**, 則傳票時間用**銷售時間**; 當車票僅有**搭乘時間**, 則傳票時間用**搭乘時間**;


# AI判讀其他各類收據
# CASE1,
1. **AI判讀**為 非三聯式發票 -> 其他各類收據
2. **AI判讀**賣方, 關鍵字"Uber" -> Seller 優步台灣支付股份有限公司, SellerBizIDNo 60543806
3. **AI判讀** TransactionDate(交易日) 2025/01/21
4. **AI判讀** TransactionAmount(交易總額) 332.00
5. 自動帶入買方(系統登入者) ->Buyer 和新管理顧問有限公司, BuyerBizIDNo 24948048
6. 自動帶入 ItemName(項目名稱) = 交通費
7. 自動帶入 Description(摘要) = 計程車車資
8. 自動帶入 DebitAmount(借方金額) = TransactionAmount/1.05 = 316.19 = 316.00
9. 自動帶入 ItemName(項目名稱) = 進項稅額
7. 自動帶入 Description(摘要) = 營業稅
8. 自動帶入 DebitAmount(借方金額) = TransactionAmount-DebitAmount = 16.00


# CASE2, 關鍵字"UNI AIR" --> TransactionDate(開票日期)
# CASE3, 關鍵字"台灣鐵路" --> TransactionDate(乘車日)
# CASE4, 高鐵關鍵圖      --> TransactionDate(發行日)
# CASE5, 臺鐵公司      --> TransactionDate(銷售時間)


# AI判讀三聯式發票 
1. **AI判讀**為 三聯式發票 
2. **AI判讀**賣方, SellerBizIDNo 60543806 -> Seller 信安旅行社股份有限公司
3. **AI判讀**買方, BuyerBizIDNo 82801155 -> Buyer 廣達多媒體有限公司
4. **AI判讀** TransactionDate(交易日) 2024/10/25
5. **AI判讀** TransactionAmount(交易總額) 1800
6. 自動帶入 ItemName(項目名稱) = 交通費
7. 自動帶入 Description(摘要) = 飛機票費用
8. 自動帶入 DebitAmount(借方金額) = TransactionAmount/1.05 = 1714.28 = 1714.00
9. 自動帶入 ItemName(項目名稱) = 進項稅額
10. 自動帶入 Description(摘要) = 營業稅
11. 自動帶入 DebitAmount(借方金額) = TransactionAmount-DebitAmount = 86.00
*買方判斷與系統登入者不同(無法正確完成傳票), 暫停作業  
