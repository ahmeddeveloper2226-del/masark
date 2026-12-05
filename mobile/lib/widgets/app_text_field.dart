import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/theme/app_theme.dart';
import '../core/theme/tokens.dart';

/// .field + .input: bold muted label above, rounded field, accent border on focus.
class AppTextField extends StatelessWidget {
  final TextEditingController? controller;
  final String? label;
  final String? hint;
  final TextInputType? keyboardType;
  final bool obscure;
  final String? Function(String?)? validator;
  final int maxLines;
  final TextInputAction? textInputAction;
  final ValueChanged<String>? onChanged;
  final ValueChanged<String>? onSubmitted;
  final Widget? suffix;
  final IconData? prefixIcon;
  final bool ltr; // force left-to-right for emails / phones / links
  final List<TextInputFormatter>? formatters;
  final bool readOnly;
  final VoidCallback? onTap;
  final int? maxLength;

  const AppTextField({
    super.key,
    this.controller,
    this.label,
    this.hint,
    this.keyboardType,
    this.obscure = false,
    this.validator,
    this.maxLines = 1,
    this.textInputAction,
    this.onChanged,
    this.onSubmitted,
    this.suffix,
    this.prefixIcon,
    this.ltr = false,
    this.formatters,
    this.readOnly = false,
    this.onTap,
    this.maxLength,
  });

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    OutlineInputBorder border(Color color, [double w = 1.5]) => OutlineInputBorder(
          borderRadius: BorderRadius.circular(Rd.md),
          borderSide: BorderSide(color: color, width: w),
        );

    return Padding(
      padding: const EdgeInsets.only(bottom: Sp.s4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (label != null) ...[
            Text(label!, style: T.small(context).copyWith(fontWeight: FontWeight.w700)),
            const SizedBox(height: Sp.s2),
          ],
          TextFormField(
            controller: controller,
            keyboardType: keyboardType,
            obscureText: obscure,
            validator: validator,
            maxLines: obscure ? 1 : maxLines,
            maxLength: maxLength,
            textInputAction: textInputAction,
            onChanged: onChanged,
            onFieldSubmitted: onSubmitted,
            inputFormatters: formatters,
            readOnly: readOnly,
            onTap: onTap,
            textDirection: ltr ? TextDirection.ltr : null,
            style: T.body(context),
            cursorColor: c.accent,
            decoration: InputDecoration(
              hintText: hint,
              hintStyle: T.muted(context).copyWith(color: c.ink300),
              counterText: '',
              filled: true,
              fillColor: c.card,
              contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              prefixIcon: prefixIcon == null ? null : Icon(prefixIcon, color: c.ink500, size: 20),
              suffixIcon: suffix,
              border: border(c.border),
              enabledBorder: border(c.border),
              focusedBorder: border(c.accent),
              errorBorder: border(c.bad),
              focusedErrorBorder: border(c.bad),
              errorStyle: T.tiny(context).copyWith(color: c.bad),
            ),
          ),
        ],
      ),
    );
  }
}
