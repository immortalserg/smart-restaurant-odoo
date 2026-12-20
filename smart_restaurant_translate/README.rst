===============================
SmartRestaurant Auto Translate
===============================

Automatic translation of product, POS category and kitchen station names through a
LibreTranslate server.

Configuration: SmartRestaurant > Configuration > Settings > Automatic translation
(LibreTranslate): enable it, set the server URL (and API key if the server needs one),
then use "Test connection".

Rules:

* Writing a name in language L (form view in L) makes L the source. All other active
  languages are queued and translated in the background.
* Text written by a person in a language (the form, or the Translate dialog) is
  marked as manual and never overwritten automatically. Clearing a language in the
  Translate dialog removes the mark.
* "Translate existing names" queues records created before the module, for languages
  that still show the same text as the user's language.

The queue is visible in SmartRestaurant > Configuration > Translation Queue, where failed
jobs can be retried. Jobs are retried up to 5 times when the server is unavailable.
