import { Component } from '@angular/core';

const dynamicTemplate = './dynamic.component.html';

@Component({
  templateUrl: dynamicTemplate,
  styleUrl: './missing.component.scss'
})
export class UnresolvedComponent {}
