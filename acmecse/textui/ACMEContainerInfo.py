#
#	ACMEContainerInfo.py
#
#	(c) 2023 by Andreas Kraft
#	License: BSD 3-Clause License. See the LICENSE file for further details.
#
"""	This module defines the *Infos* view for the ACME text UI. It has
	sub-tabs for the statistics and for the plugins and their states.
"""

from __future__ import annotations
from typing import cast, TYPE_CHECKING

from textual.app import ComposeResult
from textual import on
from textual.containers import Container, VerticalScroll
from textual.widgets import Static, TabbedContent, TabPane
from textual.timer import Timer
from rich.style import Style
from ..runtime.Logging import fontDark, fontLight
from ..runtime.Configuration import Configuration
from ..runtime.PluginSupport import requires
from ..textui import ACMETuiApp

if TYPE_CHECKING:
	from ..runtime.Management import ManagementSupport

infoTabStatistics = 'info-tab-statistics'
"""	The ID of the statistics sub-tab. """

infoTabPlugins = 'info-tab-plugins'
"""	The ID of the plugins sub-tab. """


@requires(managementSupport='acmecse.runtime.Management')
class ACMEContainerInfo(Container):
	"""	The *Infos* view for the ACME text UI. """

	managementSupport: ManagementSupport = None
	""" Injected ManagementSupport instance. """

	def __init__(self, id:str) -> None:
		"""	Initialize the view.

			Args:
				id:	The view ID.
		"""
		super().__init__(id = id)

		self._updateTimer:Timer = None
		"""	The timer to update the statistics. """

		self._infoTabs = TabbedContent(id = 'info-tabs')
		"""	The sub-tabs of the infos view. """

		self._statsView = Static(expand = True, id = 'stats-view')
		"""	The statistics view. """

		self._pluginsView = Static(expand = True, id = 'plugins-view')
		"""	The plugins view. """



	def compose(self) -> ComposeResult:
		"""	Compose the view.

			Yields:
				The view content.
		"""
		# App must be assigned here. This is a workaround because the app is not available in the constructor
		self._app = cast(ACMETuiApp.ACMETuiApp, self.app)
		"""	The application. """

		with self._infoTabs:
			with TabPane('Statistics', id = infoTabStatistics):
				with VerticalScroll():
					yield self._statsView
			with TabPane('Plugins', id = infoTabPlugins):
				with VerticalScroll():
					yield self._pluginsView



	@property
	def statsView(self) -> Static:
		"""	Return the statistics view.

			Returns:
				The statistics view.
		"""
		return self._statsView


	@property
	def pluginsView(self) -> Static:
		"""	Return the plugins view.

			Returns:
				The plugins view.
		"""
		return self._pluginsView


	def tab_changed(self, id:str) -> None:
		"""	Called when the tab is changed.

			Args:
				id:	The ID of the tab.
		"""
		if id == ACMETuiApp.tabInfo:
			if not self._updateTimer:
				self._updateTimer = self.set_interval(Configuration.textui_refreshInterval, self._statsUpdate)
			self._updateTimer.resume() # resume timer when tab becomes active again
			self._statsUpdate(True)
		else:
			# Switch of the update when the tab is not active
			if self._updateTimer:
				self._updateTimer.pause()


	@on(TabbedContent.TabActivated, '#info-tabs')
	def _infoTabChanged(self, event:TabbedContent.TabActivated) -> None:
		"""	Called when a sub-tab of the infos view is activated. Update
			the newly visible view immediately.

			Args:
				event:	The TabActivated event.
		"""
		# Don't let the event bubble up to the app. The app would otherwise
		# treat the sub-tab as the active main tab and pause the update timer.
		event.stop()
		self._statsUpdate()	# Only updates if the infos tab is active


	def _statsUpdate(self, force:bool = False) -> None:
		"""	Update the view of the currently visible sub-tab.

			Args:
				force:	Force the update.
		"""
		if not (force or self._app.tabs.active == ACMETuiApp.tabInfo):
			return

		style = Style(color=self.app.get_css_variables()['primary'])
		textStyle = Style(color=fontDark if self._app.dark else fontLight)
		match self._infoTabs.active:
			case _t if _t == infoTabPlugins:
				self.pluginsView.update(self.managementSupport.getPluginStatusRich(style=style, textStyle=textStyle))
			case _:
				self.statsView.update(self.managementSupport.getStatusRich(style=style, textStyle=textStyle))

