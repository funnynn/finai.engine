# finai.engine

# 發票類型 
1. 各類收據: 使用者登入->匯入收據->判斷屬於哪一種收據(三聯式發票OR其他各類收據)->判斷賣方->查表判斷->買方->查表
2. 電子發票類" API 24Hr串接

# 資料庫
1. 將常見的買賣方放進資料庫


# AI判讀收據等非電子發票
1. **AI判讀**為 非三聯式發票 -> 其他各類收據
2. **AI判讀**賣方, 如抓到關鍵字"Uber" -> Seller 優步台灣支付股份有限公司, SellerBizIDNo 60543806
3. **AI判讀** TransactionDate(交易日) 2025/01/21
4. **AI判讀** TransactionAmount(交易總額) 332.00
5. 自動帶入買方(系統登入者) ->Buyer 和新管理顧問有限公司, BuyerBizIDNo 24948048
6. 自動帶入 ItemName(項目名稱) = 交通費
7. 自動帶入 Description(摘要) = 計程車車資
8. 自動帶入 DebitAmount(借方金額) = TransactionAmount/1.05 = 316.19 = 316.00
9. 自動帶入 ItemName(項目名稱) = 進項稅額
7. 自動帶入 Description(摘要) = 營業稅
8. 自動帶入 DebitAmount(借方金額) = TransactionAmount-DebitAmount = 16.00
10.
11.
12. 自動計算 項目名稱費用 -> ItemNameFee = 
13. 自動計算 進項稅額 -> 
14. 自動帶入 進項稅額摘要 -> InputTaxDescription = 營業稅


# AI判讀收據等非電子發票 
1. **AI判讀**為 三聯式發票 
2. **AI判讀**賣方, SellerBizIDNo 60543806 -> Seller 信安旅行社股份有限公司
3. AI判讀買方, BuyerBizIDNo 82801155 -> Buyer 廣達多媒體有限公司, BizIDNo 82801155
4. *買方判斷與系統登入者不同(無法正確完成傳票), 暫停作業
5. 自動帶入 會計項目 -> AccountingItem = 交通費
6. 自動帶入 會計項目摘要 -> AccountingItemDescription = 機票
7. **AI判讀** 交易日 -> TransactionDate 2024/10/25
8. **AI判讀** 交易總額 ->TransactionAmount 1800
9. 自動計算 交通費 -> TrafficFee = TransactionAmount/1.05 = 1714.28 = 1714.00
10. 自動計算 進項稅額 -> InputTax = 86.00
11. 自動帶入 進項稅額摘要 -> InputTaxDescription = 營業稅
     

# AI判讀收據等非電子發票 
1. **AI判讀**為 非三聯式發票 -> 其他各類收據
2. **AI判讀**賣方, 如抓到關鍵字"UNI AIR" -> Seller 立榮航空股份有限公司, SellerBizIDNo 22958771
3. 自動帶入買方(系統登入者) ->Buyer 和新管理顧問有限公司, BuyerBizIDNo 24948048
4. 自動帶入 會計項目 -> AccountingItem = 交通費
6. 自動帶入 會計項目摘要 -> AccountingItemDescription = 機票
7. **AI判讀** 交易日 -> TransactionDate 2024/07/16
8. **AI判讀** 交易總額 ->TransactionAmount 2460
9. 自動計算 交通費 -> TrafficFee = TransactionAmount/1.05 = 2342.85 = 2343.00
10. 自動計算 進項稅額 -> InputTax = 117.00
11. 自動帶入 進項稅額摘要 -> InputTaxDescription = 營業稅


4. 自動帶入 消費類別 -> Classification = 交通費
5. 自動帶入 消費次類別 -> Category = 飛機
6. 自動帶入 摘要 -> Description = 機票費
7. AI判讀 交易日(**開票日期**) -> TransactionDate 2025/01/21
8. AI判讀 交易總額 ->TransactionAmount 332.00
9. 自動計算 銷貨總額 -> SalesAmount = TransactionAmount/1.05 = 316.19 = 316.00
10. 自動計算 交易稅 -> TransactionTax = 16.00


# AI判讀收據等非電子發票 
1. AI判讀為 非三聯式發票 -> 其他各類收據
2. AI判讀賣方, 如抓到關鍵字"台灣鐵路" -> Seller 國營臺灣鐵路股份有限公司, SellerBizIDNo 07524729
3. 自動帶入買方(系統登入者) ->Buyer 和新管理顧問有限公司, BuyerBizIDNo 24948048
4. 自動帶入 消費類別 -> Classification = 交通費
5. 自動帶入 消費次類別 -> Category = 火車
6. 自動帶入 摘要 -> Description = 車資
7. AI判讀 交易日(**搭乘日期**) -> TransactionDate 2024/07/12
8. AI判讀 交易總額 ->TransactionAmount 716.00
9. 自動計算 銷貨總額 -> SalesAmount = TransactionAmount/1.05 = 681.9 = 682.00
10. 自動計算 交易稅 -> TransactionTax = 34.00


# AI判讀收據等非電子發票 
1. AI判讀為 非三聯式發票 -> 其他各類收據
2. AI判讀賣方, 如抓到關鍵**圖** -> Seller 台灣高速鐵路股份有限公司, SellerBizIDNo 16446274
3. 自動帶入買方(系統登入者) ->Buyer 和新管理顧問有限公司, BuyerBizIDNo 24948048
4. 自動帶入 消費類別 -> Classification = 交通費
5. 自動帶入 消費次類別 -> Category = 高鐵
6. 自動帶入 摘要 -> Description = 車資
7. AI判讀 交易日(**發行日期**) -> TransactionDate 2024/07/13
8. AI判讀 交易總額 ->TransactionAmount 1490.00
9. 自動計算 銷貨總額 -> SalesAmount = TransactionAmount/1.05 = 1419.04 = 1419.00
10. 自動計算 交易稅 -> TransactionTax = 71.00


