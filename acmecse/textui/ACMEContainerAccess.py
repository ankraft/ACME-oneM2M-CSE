#
#	ACMEContainerAccess.py
#
#	(c) 2026 by Andreas Kraft
#	License: BSD 3-Clause License. See the LICENSE file for further details.
#
"""	This module defines the *Access* view for a resource in the ACME text UI.
"""

from __future__ import annotations
from typing import Optional, cast, TYPE_CHECKING

from textual import on
from textual.app import ComposeResult
from textual.containers import Container, VerticalScroll
from textual.widgets import Static
from rich.style import Style

from ..etc.Constants import RuntimeConstants as RC
from ..resources.Resource import Resource
from ..runtime.Logging import fontDark, fontLight
from ..runtime.PluginSupport import requires
from .ACMEFieldOriginator import ACMEInputField

if TYPE_CHECKING:
	from ..runtime.RichViews import RichViews
	from ..services.SecurityManager import SecurityManager


@requires(richViews='acmecse.runtime.RichViews')
@requires(securityManager='acmecse.services.SecurityManager')
class ACMEContainerAccess(Container):
	"""	The *Access* view for a resource. It shows the entries that can grant access to the
		resource, and, if an originator is entered, which permissions it has and why.
	"""

	richViews: RichViews = None
	"""	Injected RichViews instance. """

	securityManager: SecurityManager = None
	"""	Injected SecurityManager instance. """


	def __init__(self, id:str) -> None:
		"""	Initialize the view.

			Args:
				id:	The view ID.
		"""
		super().__init__(id = id)

		self.resource:Optional[Resource] = None
		"""	The resource to show the access rights for. """

		self._originatorField = ACMEInputField(label = 'Originator',
											   placeholder = 'Originator to check, or empty for the rules only. Press Enter to apply.',
											   id = 'access-originator')
		"""	The input field for the originator. It is kept when another resource is selected. """

		self._accessView = Static(id = 'access-view', expand = True)
		"""	The view for the access rights. """


	def compose(self) -> ComposeResult:
		"""	Build the view.

			Yields:
				The view content.
		"""
		yield self._originatorField
		with VerticalScroll(id = 'access-view-container'):
			yield self._accessView


	def updateResource(self, resource:Resource, render:bool = True) -> None:
		"""	Set the resource to show the access rights for.

			Args:
				resource:	The resource.
				render:	Render the view now. If *False*, it is rendered with the next ``render()`` call,
					e.g. when the tab becomes visible.
		"""
		self.resource = resource

		# Suggest the creator, the CSE admin, and the originators in the rules
		suggestions = [ RC.cseOriginator ]
		if (creator := resource.getOriginator()):
			suggestions.insert(0, creator)
		for rule in self.securityManager.getAccessRules(resource):
			for originator in (rule.acr or {}).get('acor', []):
				if originator not in suggestions:
					suggestions.append(originator)
		self._originatorField.setSuggestions(suggestions)

		if render:
			self.renderAccess()


	def renderAccess(self) -> None:
		"""	Render the access rights of the current resource for the entered originator.
		"""
		if not self.resource:
			self._accessView.update('')
			return
		style = Style(color = self.app.get_css_variables()['primary'])
		textStyle = Style(color = fontDark if self.app.dark else fontLight)	# type: ignore[attr-defined]
		originator = self._originatorField.value.strip() or None
		self._accessView.update(self.richViews.getAccessRich(self.resource.ri, originator, style = style, textStyle = textStyle))


	@on(ACMEInputField.Submitted)
	def originatorSubmitted(self) -> None:
		"""	Render the view again when the originator is submitted.
		"""
		self.renderAccess()
