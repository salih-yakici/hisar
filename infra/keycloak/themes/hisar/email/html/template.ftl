<#macro emailLayout>
<html lang="${locale.language}" dir="${(ltr)?then('ltr','rtl')}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <style>a { color: #105BFF; font-weight: 600; }</style>
</head>
<body style="margin:0;padding:0;background:#f4f5f8;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f5f8;padding:32px 16px;">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;border-radius:18px;overflow:hidden;border:1px solid #e3e5ec;">
        <tr><td style="background:#21232E;padding:22px 28px;font-family:Inter,Segoe UI,Helvetica,Arial,sans-serif;">
          <table role="presentation" cellpadding="0" cellspacing="0"><tr>
            <td style="width:34px;height:34px;background:#105BFF;border-radius:9px;vertical-align:middle;padding:0 0 0 8px;">
              <div style="width:17px;height:4px;border-radius:2px;background:#5EEAD4;margin:0 0 3px 0;font-size:0;line-height:0;">&nbsp;</div>
              <div style="width:12px;height:4px;border-radius:2px;background:#ffffff;margin:0 0 3px 0;font-size:0;line-height:0;">&nbsp;</div>
              <div style="width:6px;height:4px;border-radius:2px;background:#a9c3ff;font-size:0;line-height:0;">&nbsp;</div>
            </td>
            <td style="padding-left:12px;font-size:19px;font-weight:600;letter-spacing:-0.3px;color:#ffffff;font-family:Inter,Segoe UI,Helvetica,Arial,sans-serif;">Fabreon</td>
          </tr></table>
        </td></tr>
        <tr><td style="height:3px;line-height:3px;font-size:0;background:#5EEAD4;background-image:linear-gradient(90deg,#5EEAD4,#8B5CF6);">&nbsp;</td></tr>
        <tr><td style="background:#ffffff;padding:28px 28px 24px 28px;font-family:Inter,Segoe UI,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.6;color:#21232E;">
          <#nested>
        </td></tr>
      </table>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;">
        <tr><td style="padding:16px 4px 0 4px;font-family:Inter,Segoe UI,Helvetica,Arial,sans-serif;font-size:12px;line-height:1.5;color:#5c6375;">
          ${msg("hisarEmailFooter")}
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>
</#macro>
