<#macro emailLayout>
<html lang="${locale.language}" dir="${(ltr)?then('ltr','rtl')}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <style>a { color: #2e67ff; font-weight: 600; }</style>
</head>
<body style="margin:0;padding:0;background:#fcfcfc;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#fcfcfc;padding:32px 16px;">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;">
        <tr><td style="padding:0 4px 20px 4px;font-family:'Open Sans',Segoe UI,Helvetica,Arial,sans-serif;">
          <table role="presentation" cellpadding="0" cellspacing="0"><tr>
            <td style="width:32px;height:32px;background:#2e67ff;border-radius:8px;text-align:center;vertical-align:middle;color:#ffffff;font-size:16px;font-weight:700;font-family:'Open Sans',Segoe UI,Helvetica,Arial,sans-serif;">H</td>
            <td style="padding-left:10px;font-size:18px;font-weight:700;color:#0e142b;font-family:'Open Sans',Segoe UI,Helvetica,Arial,sans-serif;">Hisar</td>
          </tr></table>
        </td></tr>
        <tr><td style="background:#ffffff;border:1px solid #e7e4e4;border-radius:16px;padding:28px 28px 24px 28px;font-family:'Open Sans',Segoe UI,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.6;color:#0e142b;">
          <#nested>
        </td></tr>
        <tr><td style="padding:16px 4px 0 4px;font-family:'Open Sans',Segoe UI,Helvetica,Arial,sans-serif;font-size:12px;line-height:1.5;color:#5c6375;">
          ${msg("hisarEmailFooter")}
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>
</#macro>
