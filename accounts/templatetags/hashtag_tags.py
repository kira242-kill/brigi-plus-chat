
import re

from django import template
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def hashtagify(value):
    """
    Transforme les hashtags en liens vers leurs pages dédiées.
    Préserve le texte, la ponctuation et les retours à la ligne.
    """
    text = str(value or '')

    pattern = re.compile(r'(?<!\w)#([\w]{1,100})', flags=re.UNICODE)

    parts = []
    last_position = 0

    for match in pattern.finditer(text):
        # Texte situé avant le hashtag.
        before = text[last_position:match.start()]

        for index, line in enumerate(before.split('\n')):
            parts.append(format_html('{}', line))
            if index < len(before.split('\n')) - 1:
                parts.append(format_html('<br>'))

        hashtag_name = match.group(1).casefold()

        hashtag_url = reverse(
            'hashtag_detail',
            kwargs={'hashtag_name': hashtag_name}
        )

        parts.append(format_html(
            '<a class="hashtag-link" href="{}">#{}</a>',
            hashtag_url,
            match.group(1)
        ))

        last_position = match.end()

    # Texte restant après le dernier hashtag.
    remaining = text[last_position:]
    remaining_lines = remaining.split('\n')

    for index, line in enumerate(remaining_lines):
        parts.append(format_html('{}', line))

        if index < len(remaining_lines) - 1:
            parts.append(format_html('<br>'))

    return mark_safe(''.join(str(part) for part in parts))
